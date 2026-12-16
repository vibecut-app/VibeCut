# Manual editor: known issues

| ID | Severity | Issue | Found | Status |
| --- | --- | --- | --- | --- |
| KI-01 | low (env) | test_adjust "the pan the camera meant is kept" fails in the cloud container (ffmpeg 9 static build, its vid.stab path); fails the same on main. Passes expected on her Mac. | it. 1 | open, not a regression |
| KI-02 | low (env) | In the cloud container test_frontdoor (no `swiftc`), test_habits (no Vision labels), test_export_colour / test_recent (colour readings 3–6 / 255 off with ffmpeg 9) fail; checked against a clean main checkout, see ITERATION_LOG. | it. 1 | open, not a regression |
| KI-03 | medium (UX) | Several shots picked: the inspector now has Delete / Copy / Cut, speed presets, volume, mute / sound on for all of them (one turn each). Colour and effects for several at once not yet. | it. 1 | fixed it. 5 (colour sliders and effects for all picked shots) |
| KI-04 | low | ⌘B (iMovie / CapCut's split key) was not bound. | it. 1 | fixed it. 1 (driven: 8 → 9 shots) |
| KI-05 | low | Paste always lands at a cut (never splits a shot under the playhead as iMovie does). Deliberate, see ARCHITECTURE; revisit if it confuses. | it. 1 | by design |
| KI-06 | low | Music fades are linear only. | it. 1 | F12, phase 3 |
| KI-07 | info | test_dna "…while the cut, the look and the music are all there" fails on main too in this container. | it. 1 | open, not a regression |
| KI-08 | info | Cut + paste of the only shot of a part (e.g. the Hook) empties that part, which is removed; the shot lands in the target part. Expected for a magnetic storyline, but the part's title is lost. | it. 1 | watch |
| KI-09 | info (env) | test_tutorial is unsteady in the cloud container: 1, 4 and 22 failed checks on runs of the same code, and 1 / 22 on clean main. test_voiceover_app / test_voiceover_record need macOS `say`. | it. 3 | open, not a regression |
| KI-10 | medium (UX) | A fade (or any blend) picked at a cut where the next shot starts at its clip's first frame can't blend (no footage before it), so it becomes a cut. The export says so in words and the check lists it, but the timeline's dot still shows the pick. Premiere solves it with "start at cut" alignment (all of the blend from the outgoing shot's spare footage); planned. | it. 4 (Scenario A) | fixed it. 5: start-at-cut / end-at-cut alignment, the blend takes its frames from whichever side has them; becomes a cut only when neither side has enough |
| KI-11 | info | The rendered-file check flagged "a stray frame at the cut from shot 3 to 4" on Scenario A's export. Shot 4 is a synthetic Game-of-Life clip whose first frame differs from all the rest by construction, so this is likely the check reading the test footage, not a fault of the export. To be looked at again on real footage. | it. 4 | watch |
| KI-12 | low (UX) | In a cut built by hand, Media marks every clip not yet on the timeline "Out" / Left out, the rough cut's word for a clip it rejected. It reads as a judgement nobody made. | it. 4 | fixed it. 5: in a hand-built cut the tab is \"Not in yet\", no red badge |
| KI-13 | low | Home: picking clips with "New film" did nothing (the browser's file list was cleared before it was read), and what was picked appeared below the fold. Also on main. | it. 4 | fixed it. 4 (driven: 8 files → Create film) |
| KI-14 | low | A cut built by hand exported as "Your cut <date>.mp4" (the hand-built board's internal name). | it. 4 | fixed it. 4: the video's own name ("Project 3 <date>.mp4") |
| KI-15 | low | A photo is held at most 6 s as a shot (its still clip's length); longer needs Freeze. Its rotation from the phone's EXIF tag and HEIC reading (ffmpeg, else the Mac's `sips`) are untried on real phone photos. | it. 7 | open |
