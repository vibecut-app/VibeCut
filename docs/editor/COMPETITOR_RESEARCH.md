# Manual editing: iMovie (Mac) vs CapCut Desktop vs Premiere Pro

Research date: 2026-12-12. Purpose: feature parity for VibeCut's hand-editing
tools. **None of these apps was run or tested.** Every row comes from the
vendors' own help pages (or is marked otherwise). Where a page could not be
read in full or does not say, the cell says **unconfirmed**.

Source quality notes:
- Apple's iMovie guide pages read cleanly; most iMovie rows are confirmed.
- Adobe's new `helpx.adobe.com/premiere/desktop/...` pages returned only
  navigation when fetched; the article titles and meta descriptions confirm a
  feature exists, but step detail often could not be read. The Mac shortcut
  sheet and the older "audio transitions" page were readable.
- CapCut's official docs are thin (marketing "features" pages, a few help
  articles). The desktop tutorial hub (capcut.com/resource/capcut-desktop-
  tutorial) failed to load. CapCut shortcuts beyond Split / Space / arrows are
  from a third-party cheat sheet and marked **unconfirmed (3rd-party)**.

Key to "Timeline effect": **ripple** = later clips move to close or open
space; **gap** = an empty space is left; **overwrite** = covers what is there.

## Sources (short names used in tables)

| Tag | URL |
| --- | --- |
| iM-keys | https://support.apple.com/guide/imovie/keyboard-shortcuts-movd9d8f91e8/mac |
| iM-trim | https://support.apple.com/guide/imovie/trim-clips-movf8b8fc9b2/mac |
| iM-split | https://support.apple.com/guide/imovie/move-and-split-clips-mov16b2ea79a/mac |
| iM-fade | https://support.apple.com/guide/imovie/fade-audio-move7a2dcdc6/mac |
| iM-vol | https://support.apple.com/guide/imovie/change-audio-volume-mov3b5ded23e/mac |
| iM-detach | https://support.apple.com/guide/imovie/add-audio-from-a-video-clip-mov267936bb2/mac |
| iM-speed | https://support.apple.com/guide/imovie/change-clip-speed-mov6c442b2eb/mac |
| iM-freeze | https://support.apple.com/guide/imovie/add-freeze-frames-mov772ab4a71/mac |
| iM-trans | https://support.apple.com/guide/imovie/add-transitions-movcaedc4dbd/mac |
| iM-pip | https://support.apple.com/guide/imovie/create-a-picture-in-picture-effect-mova1aaa682b/mac |
| iM-cutaway | https://support.apple.com/guide/imovie/create-a-cutaway-effect-movf525350f0/mac |
| iM-color | https://support.apple.com/guide/imovie/adjust-a-clips-color-movf2a3f0f42/mac |
| iM-export | https://support.apple.com/guide/imovie/export-a-movie-trailer-or-clip-as-a-file-move6e0cb2ad/mac |
| iM-titles | https://support.apple.com/guide/imovie/add-titles-mov4d3dce7ba/mac |
| iM-toc | https://support.apple.com/guide/imovie/welcome/mac |
| Pr-keys | https://helpx.adobe.com/au/premiere-pro/using/print-premiere-pro-cc-shortcuts-mac.chromeless.html |
| Pr-afx | https://helpx.adobe.com/lu_en/premiere-pro/using/audio-transitions.html |
| Pr-fade | https://helpx.adobe.com/premiere/desktop/add-audio-effects/apply-audio-transitions/fade-in-or-fade-out-clip-audio.html |
| Pr-handles | https://helpx.adobe.com/premiere/desktop/add-video-effects/apply-video-transitions/clip-handles-settings.html |
| Pr-trans | https://helpx.adobe.com/in/premiere-pro/using/transition-overview-applying-transitions.html |
| Pr-ripple | https://helpx.adobe.com/premiere/desktop/edit-projects/trim-clips/perform-ripple-edits.html |
| Pr-roll | https://helpx.adobe.com/premiere/desktop/edit-projects/trim-clips/perform-rolling-edits.html |
| Pr-slip | https://helpx.adobe.com/premiere/desktop/edit-projects/trim-clips/perform-slip-edits.html |
| Pr-jl | https://helpx.adobe.com/premiere/desktop/edit-projects/trim-clips/perform-j-cuts-and-l-cuts.html |
| Pr-trimmode | https://helpx.adobe.com/premiere/desktop/edit-projects/trim-clips/edit-in-trim-mode.html |
| Pr-tools | https://helpx.adobe.com/premiere/desktop/get-started/tour-the-workspace/tools-panel-and-options-panel.html |
| Pr-srt-in | https://helpx.adobe.com/premiere/desktop/add-text-images/insert-captions/import-caption-file-from-third-party-service.html |
| Pr-srt-out | https://helpx.adobe.com/premiere/desktop/render-and-export/export-files/export-caption-tracks.html |
| Pr-capfmt | https://helpx.adobe.com/premiere/desktop/add-text-images/insert-captions/supported-file-formats-for-captions.html |
| Pr-export | https://helpx.adobe.com/premiere/desktop/render-and-export/export-files/overview-of-export-settings.html |
| Pr-trackfx | https://helpx.adobe.com/mena_en/premiere/desktop/add-audio-effects/apply-audio-effects/adjust-audio-track-effects-in-timeline.html |
| CC-pc | https://www.capcut.com/resource/pc-professional-video-editor |
| CC-use | https://www.capcut.com/resource/how-to-use-capcut |
| CC-split | https://www.capcut.com/features/how-to-split-a-video-capcut-workflow |
| CC-trim | https://www.capcut.com/features/how-to-trim-a-video-capcut-workflow |
| CC-fade | https://www.capcut.com/features/how-to-fade-out-audio-capcut-workflow |
| CC-xfade | https://www.capcut.com/features/how-to-crossfade-audio-capcut-workflow |
| CC-kf | https://www.capcut.com/help/keyframes-in-capcut-pc |
| CC-srt-in | https://www.capcut.com/help/how-to-import-subtitles |
| CC-srt-out | https://www.capcut.com/help/captions-fail-to-export |
| CC-freeze | https://www.capcut.com/features/how-to-freeze-frame-a-video-capcut-workflow |
| CC-rev | https://www.capcut.com/help/reverse-feature |
| CC-key | https://www.capcut.com/resource/how-to-remove-green-screen-in-capcut |
| CC-3p | https://fastshortcuts.com/shortcuts/capcut/ (third-party, **unconfirmed**) |
| CC-3p2 | https://capcutguide.com/capcut-keyboard-shortcuts/ (third-party, **unconfirmed**) |

---

## A. Media management

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Import | Get clips in | Cmd-I; Library / Events browser | Media panel, drag in (path unconfirmed) | Project panel, File > Import (Cmd-I unconfirmed) | none | iMovie (one shortcut) | iM-keys |
| Add to timeline | Place clip | E = add to end; W = insert at playhead; Q = connect above playhead clip | drag from Media; add button on thumbnail (unconfirmed) | drag; insert / overwrite (`,` / `.` unconfirmed) | iMovie E/W ripple; Q connects (no ripple) | iMovie (three verbs, three keys) | iM-keys |
| Favourite / reject | Sort good from bad | F favourite, U unmark, Delete in browser = reject | none found | ratings / labels (unconfirmed) | none | iMovie | iM-keys |
| Select part of a source | Keep only a range | hold R + drag | unconfirmed | I / O in Source Monitor | — | iMovie (R-drag) | iM-keys, Pr-keys |
| Proxies | Smooth playback of 4K | none (optimise media, unconfirmed) | Proxy Mode; preview resolution lower | proxies (unconfirmed detail) | none | CapCut (one toggle) | CC-pc |

## B. Essential timeline editing

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Split at playhead | Cut a clip in two | Modify > Split Clip; Cmd-B | Split button above timeline; Cmd-B | Add Edit Cmd-K (selected/targeted tracks); Shift-Cmd-K all tracks; Razor tool C | nothing moves | CapCut / iMovie (Cmd-B, one key, button visible) | iM-split, iM-keys, CC-pc, Pr-keys |
| Split + delete a side | Drop the head or tail fast | Trim to selection: R-drag then Option-/ ("Trim Selection") | Delete left / Delete right (toolbar); Q / W unconfirmed (3rd-party) | Ripple Trim Previous / Next Edit to Playhead Q / W | ripples (closes up) | CapCut/Premiere (Q/W: one key, no gap) | CC-use, Pr-keys, iM-trim |
| Trim by dragging edge | Shorten / extend | drag clip edge in timeline; extend needs unused footage | drag edge (gaps vs ripple depends on main track magnet, see C) | Selection tool drag = trim, leaves gap; Cmd-drag or Ripple tool B = ripple (Cmd-drag unconfirmed) | iMovie primary storyline ripples (magnetic, unconfirmed on page); Premiere leaves gap unless ripple | iMovie (no mode to think about) | iM-trim, Pr-tools |
| Clip trimmer / precision editor | Choose which frames, keep length | Cmd-\ clip trimmer (drag middle to slip); Cmd-/ precision editor (double-click an edge) | none | Trim mode / Trim Monitor | trimmer slips without moving neighbours | iMovie (double-click edge opens it) | iM-trim, iM-keys, Pr-trimmode |
| Delete | Remove a clip | Delete (ripples in main row) | Delete (with magnet on, main track closes; unconfirmed) | Clear = Forward Delete → **gap**; Ripple Delete = Shift-Forward Delete / Opt-Delete | Premiere separates the two; iMovie/CapCut close by default | Premiere for control; iMovie for beginners | iM-keys, Pr-keys |
| Delete a gap | Close an empty space | n/a (no gaps in primary storyline, unconfirmed) | magnet closes gaps automatically | select gap + Delete = ripple delete (unconfirmed) | ripple | CapCut (gaps never appear) | CC-pc |
| Move / reorder | Change order | drag; blue outline shows landing spot | drag; magnet reflows main track (unconfirmed) | drag = overwrite; Cmd-drag on drop = insert (unconfirmed) | iMovie insert-reflow; Premiere overwrite | iMovie | iM-split |
| Nudge | Move by a frame | none found | unconfirmed | Cmd-Left/Right 1 frame; Shift-Cmd-Left/Right 5 frames | moves selection, may overwrite | Premiere | Pr-keys |
| Copy / paste / duplicate | Reuse a clip | Cmd-C / Cmd-V | Cmd-C / Cmd-V (3rd-party) | Cmd-V; Paste Insert Shift-Cmd-V; Duplicate Shift-Cmd-/ | paste insert ripples | Premiere (insert vs overwrite explicit) | iM-keys, CC-3p, Pr-keys |
| Paste attributes | Copy a look/fix to other clips | Paste adjustments (Option-Cmd-V family) | unconfirmed | Paste Attributes Opt-Cmd-V (dialog to choose) | none | Premiere (choose which) | iM-keys, Pr-keys |
| Undo / redo | Safety | Cmd-Z / Shift-Cmd-Z | Cmd-Z / Shift-Cmd-Z (3rd-party) | Cmd-Z / Shift-Cmd-Z | — | all same | iM-keys, Pr-keys |
| Multi-select | Act on several clips | Cmd-A all; Shift-Cmd-A none; drag clips together (move "one or more") | Cmd-click / drag marquee (unconfirmed) | Cmd-A / Shift-Cmd-A; Track Select A (everything to the right) | — | Premiere (Track Select for "everything after") | iM-keys, iM-split, Pr-keys |
| Select whole clip vs range | Choose scope | X = whole clip; R-drag = range | unconfirmed | Opt-click selects one side of linked A/V (unconfirmed) | — | iMovie | iM-keys |

## C. Advanced timeline

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Ripple edit | Trim and keep the rest touching | default behaviour in primary storyline (unconfirmed wording) | default on main track with **Main track magnet** on (toggle; P unconfirmed) | Ripple Edit tool B; Q/W to playhead | later clips shift | CapCut (magnet toggle visible) | CC-pc, Pr-ripple, Pr-keys |
| Roll edit | Move a cut, total length same | precision editor: drag the edit line | none found | Rolling Edit tool N; Extend Edit E / Shift-Q / Shift-W | neighbours trade frames, nothing else moves | Premiere (E = extend to playhead) | iM-trim, Pr-roll, Pr-keys |
| Slip | Change which frames show, same slot | clip trimmer: drag middle | none found | Slip tool Y | none | iMovie (no tool switch) | iM-trim, Pr-slip |
| Slide | Move clip, neighbours absorb | none found | none found | Slide tool U | neighbours trimmed | Premiere only | Pr-keys |
| Tracks / layers | Overlay, B-roll, music | primary storyline + connected clips above (video) / below (audio) | main track + overlay tracks; multi-track | unlimited V/A tracks | iMovie connected clips ride with their parent | iMovie (attachment is automatic) | iM-pip, CC-pc |
| Linking A/V | Keep sound with picture | attached; Detach Audio Option-Cmd-B | **Linkage** toggle (`~` unconfirmed) | Link Cmd-L; linked selection toggle (unconfirmed) | linked parts move/trim together | CapCut (one toggle) | iM-detach, CC-3p, Pr-keys |
| J / L cuts (split edit) | Sound leads/trails picture | precision editor: drag blue audio waveform edge | detach audio then trim (unconfirmed) | Opt-drag audio edge / rolling edit on audio (page body unreadable) | — | iMovie (visual in precision editor) | iM-trim, Pr-jl |
| Snapping | Line things up | none found (skimming only) | Auto snapping toggle; N (3rd-party) | Snap S | — | Premiere/CapCut (one key) | Pr-keys, CC-pc, CC-3p |
| Markers | Note a moment, sync to beat | none in project (only "lines marking event clips") | unconfirmed (marker button exists per 3rd-party; key unconfirmed) | Add Marker M | none | Premiere | Pr-keys, iM-toc |

## D. Transform / PiP / crop

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Picture-in-picture | Second view inset | drag clip above (green +), Video Overlay Settings > Picture in Picture, drag corners in viewer | put clip on overlay track, drag/scale in player (unconfirmed) | Motion: position/scale in Effect Controls, or direct in Program monitor (unconfirmed) | connected clip, no ripple | iMovie | iM-pip |
| Cutaway | B-roll over A-roll | Overlay > Cutaway; Fade slider or fade handles; Opacity slider | overlay track (unconfirmed) | V2 track | none | iMovie | iM-cutaway |
| Crop / fill | Remove bars, reframe | Crop button (Fit / Crop to Fill / Ken Burns; unconfirmed detail) | Transform / crop in right panel (unconfirmed) | Crop effect / Scale to frame (unconfirmed) | none | iMovie (Crop to Fill one click) | iM-toc |
| Position / scale / rotate | Reframe | limited (crop, rotate buttons; unconfirmed) | Video > Transform: Position, Scale, keyframeable | Effect Controls > Motion | none | CapCut | CC-kf |

## E. Speed

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Constant speed | Slow-mo / fast | Speed button: Slow (50%) / Fast (2x) / Custom; slider on top of clip | Speed > Normal (path unconfirmed) | Speed/Duration Cmd-R (dialog; ripple checkbox unconfirmed); Rate Stretch R (drag edge) | iMovie: clip gets longer/shorter, ripples | iMovie (slider on the clip) | iM-speed, Pr-keys |
| Preserve pitch | Natural voice at speed | Preserve Pitch checkbox | unconfirmed | Maintain Audio Pitch (unconfirmed) | — | iMovie | iM-speed |
| Speed of a range / ramp | Ramp into slow-mo | R-drag range, set speed; **Smooth** checkbox = gradual | Speed > Curve presets (bullet, montage, jump cut) + custom | Time remapping keyframes (unconfirmed) | ripples | CapCut (presets) | iM-speed, CC-use |
| Reverse | Play backwards | Reverse checkbox | Reverse button in toolbar (processes; blocked by speed/keyframes) | Speed/Duration > Reverse Speed (unconfirmed) | none | iMovie (checkbox) | iM-speed, CC-rev |
| Freeze frame | Hold a moment | Modify > Add Freeze Frame: 3 s, inserted at playhead, no audio, edges draggable; Remove Freeze Frame restores | Freeze on selected clip (button; default length unconfirmed) | Insert Frame Hold Segment / Add Frame Hold (unconfirmed) | iMovie: inserted, later clips ripple | iMovie | iM-freeze, CC-freeze |

## F. Audio

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Fade handles on the clip** | Fade in/out without menus | hover audio → fade handles appear at clip ends; drag inward | Fade in / Fade out duration in Audio panel (slider/handle unconfirmed) | expand track; drag fade handles on clip edges; **Option** constrains to one axis (vertical = slope, horizontal = length); **Shift** changes one side of a crossfade | none | iMovie (appears on hover, one drag) | iM-fade, Pr-afx, Pr-fade, CC-fade |
| Crossfade | Smooth between two sounds | (precision editor / overlap; unconfirmed) | overlap on two tracks, fade out + fade in | audio transitions: Constant Power, Constant Gain, Exponential Fade; default audio transition Shift-Cmd-D; default duration in Preferences > Timeline | Premiere: on the cut, needs handles | Premiere | Pr-afx, Pr-keys, CC-xfade |
| Volume | Balance levels | drag horizontal volume line on waveform (shows %); Volume button | Volume slider in Audio panel (unconfirmed path) | drag rubber band on clip; gain (unconfirmed) | none | iMovie (line on the clip) | iM-vol |
| Volume keyframes | Dip under speech | Option-click line (≥2 keyframes), drag; or R-drag range then drag line (fades added at edges) | keyframe diamond next to Volume (unconfirmed for audio) | Cmd-click rubber band (unconfirmed) | none | iMovie (R-drag range = auto ramps) | iM-vol |
| Mute | Silence a clip | Volume > Mute; Shift-Cmd-M | unconfirmed | track M button / clip disable (unconfirmed) | none | iMovie | iM-vol, iM-keys |
| Detach / extract audio | Edit sound separately | Modify > Detach Audio, Option-Cmd-B → green audio clip attached below | Extract audio (Shift-Cmd-S, 3rd-party) | Unlink (no default shortcut listed) | becomes its own clip | iMovie | iM-detach, CC-3p |
| Ducking | Music lower under voice | "lower volume of other clips" in audio adjustments (**unconfirmed**, page didn't say) | unconfirmed | Essential Sound > Ducking (unconfirmed) | none | unconfirmed | iM-vol |
| EQ / noise | Clean sound | audio effects + equalizer presets, noise reduction (page failed to load: unconfirmed) | voice enhance / noise reduction (unconfirmed) | audio effects in Effects panel; track effects in timeline | none | unconfirmed | Pr-trackfx |
| Voiceover | Record narration | V opens voiceover controls | Record button (unconfirmed) | Voice-over record button on track header (unconfirmed) | lands at playhead | iMovie (V) | iM-keys |

## G. Transitions

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Add transition | Soften a cut | drag from Transitions browser to a cut; Cmd-T cross dissolve at selected edit (whole clip = both ends); double-click transition = both ends of selected clip | Transitions panel (left), drag onto cut | Effects panel drag; Cmd-D default video, Shift-Cmd-D audio, Shift-D both to selection | overlaps, length unchanged (iMovie/Premiere unconfirmed) | iMovie (Cmd-T) | iM-trans, CC-use, Pr-keys |
| Default duration | Consistent pacing | iMovie > Settings: 0.5 s standard, 2 s theme | unconfirmed | Preferences > Timeline (audio default given) | — | iMovie | iM-trans, Pr-afx |
| Automatic transitions | Zero effort | "Automatic content" with a theme | unconfirmed | none | — | iMovie | iM-trans |
| **Insufficient handles** | Transition wider than spare footage | "the longest possible duration is used instead" | unconfirmed | Insufficient media warning; repeats/fixes via handles (page body unreadable; "Trim at least 15 frames off each clip for a centered 1:00 transition") | iMovie shortens silently; Premiere warns | iMovie (never fails) | iM-trans, Pr-handles, Pr-trans |

## H. Colour

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Auto fix | One click | Color Balance > Auto | unconfirmed | Lumetri auto (unconfirmed) | none | iMovie | iM-color |
| Match colour | Shots look alike | Match Color (sample another clip's frame) | unconfirmed | Lumetri Color Match (unconfirmed) | none | iMovie | iM-color |
| White balance / skin | Remove cast | White Balance (click grey/white); Skin Tone Balance | unconfirmed | Lumetri WB eyedropper (unconfirmed) | none | iMovie | iM-color |
| Sliders | Fine adjust | multislider shadows / brightness / contrast / highlights; Saturation; Temperature | Adjust section in right panel (keyframeable) | Lumetri panel | none | iMovie (one multislider) | iM-color, CC-kf |
| Copy look | Same grade everywhere | paste adjustments | unconfirmed | Paste Attributes / adjustment layer | none | Premiere | iM-keys, Pr-keys |

## I. Text / captions / subtitles

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Titles | Words on screen | Titles browser (Cmd-3 tab), drag above clip | Text panel (left): presets, effects, templates | Essential Graphics / Type tool (unconfirmed) | connected / own track | CapCut (templates) | iM-keys, iM-titles, CC-use |
| Style all captions | Consistency | per title | edit one, tick "Apply to all captions" | caption track style (unconfirmed) | none | CapCut | CC-srt-in |
| Import SRT | Bring subtitles | none found | Captions > Add Captions > Import file (.srt or timecoded .txt, UTF-8) → editable text blocks | import caption file (SRT and others) onto a caption track | new track | CapCut | CC-srt-in, Pr-srt-in, Pr-capfmt |
| Export SRT | Upload subtitles separately | none found | Export > Caption Export (not Video Export), SRT or TXT | export caption track as sidecar or burned in (detail unreadable) | — | CapCut | CC-srt-out, Pr-srt-out |

## J. Keyframes

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Keyframe properties | Animate over time | volume only (Option-click); Ken Burns start/end (unconfirmed) | diamond next to Position, Scale, Opacity (Video/Transform/Adjust) at the playhead | stopwatch per property in Effect Controls (unconfirmed) | none | CapCut (diamond at playhead) | iM-vol, CC-kf |

## K. Effects / masks / chroma key

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Green screen | Replace background | Overlay > Green/Blue Screen (listed in guide; detail unconfirmed) | Video > Remove BG > Chroma Key: eyedropper, Strength, Shadow, Feather; Auto cutout alternative | Ultra Key (unconfirmed) | overlay track | CapCut | CC-key, iM-cutaway |
| Masks | Limit an effect | none found | mask categories exist (panel path unconfirmed) | mask on effect (unconfirmed) | none | unconfirmed | CC-key |
| Clip filters / effects | Stylise | clip filters (unconfirmed) | Effects panel (unconfirmed) | Effects panel | none | unconfirmed | — |

## L. Playback / preview

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Play / pause | Watch | Space; / plays selection; \ plays selection from start | Space | Space; J/K/L shuttle | — | Premiere (J/K/L) | iM-keys, CC-pc, Pr-keys |
| Skimming | Scrub by hovering | skimmer (Shift-S silences skim audio) | unconfirmed | none | — | iMovie | iM-keys |
| Loop | Repeat a section | Cmd-L | unconfirmed | loop toggle (unconfirmed) | — | iMovie | iM-keys |
| Full screen | Judge it | Shift-Cmd-F, Esc | Cmd-Ctrl-F (3rd-party) | Ctrl-` | — | iMovie | iM-keys, CC-3p, Pr-keys |
| Preview quality | Smooth playback | unconfirmed | preview resolution in player; proxy mode | playback resolution (unconfirmed); Render Return | — | CapCut | CC-pc, Pr-keys |

## M. Project management

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| New project | Start | Cmd-N | home screen "Create project" (unconfirmed) | File > New (unconfirmed key) | — | iMovie | iM-keys |
| Save | Not lose work | autosave (no save shortcut on page) | autosave (unconfirmed) | Cmd-S | — | iMovie/CapCut (never think about it) | Pr-keys |
| Projects view | Find work | 2 = Projects, 1 = Library | home grid (unconfirmed) | Project panel / bins | — | iMovie | iM-keys |

## N. Export settings

| Feature | Problem solved | iMovie | CapCut | Premiere | Timeline effect | Most intuitive | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Export file | Get the video out | File > Share > File: title/tags, Format (video+audio / audio only), Resolution (up to native 4K), Quality (Custom = bitrate slider), Compress; name + location after Next | Export button: resolution up to 4K, frame rate up to 60, MP4/MOV, codec, bitrate; "Export audio" MP3/WAV/FLAC | Export Media Cmd-M; export settings reference (presets, format, bitrate) | — | iMovie (fewest choices) / CapCut (one dialog with everything) | iM-export, CC-use, Pr-export, Pr-keys |
| Export a range | Just one part | select clip, share it (unconfirmed) | Shift-X range (3rd-party) | In/Out range | — | Premiere | CC-3p2 |
| Social presets | Post | Share to social platforms | direct share (unconfirmed) | presets (unconfirmed) | — | iMovie | iM-toc |

---

## Keyboard shortcuts (Mac)

iMovie: iM-keys. Premiere: Pr-keys (default Mac set). CapCut: Cmd-B, Space,
arrows confirmed on CC-pc; everything marked (3p) is from CC-3p / CC-3p2 and
**unconfirmed**. "—" = no default shortcut found.

| Action | iMovie | CapCut | Premiere |
| --- | --- | --- | --- |
| Play / pause | Space | Space | Space |
| Shuttle J / K / L | unconfirmed (not on page) | unconfirmed | J / K / L |
| Split at playhead | Cmd-B | Cmd-B | Cmd-K (all tracks Shift-Cmd-K) |
| Undo / redo | Cmd-Z / Shift-Cmd-Z | Cmd-Z / Shift-Cmd-Z (3p) | Cmd-Z / Shift-Cmd-Z |
| Delete (leave gap) | — (Delete ripples in storyline) | Delete (3p) | Forward Delete (Clear) |
| Ripple delete | Delete | Delete with magnet on (unconfirmed) | Shift-Forward Delete / Opt-Delete |
| Delete left / right of playhead | Option-/ trims to R-selection | Q / W (3p) | Q / W (ripple trim to playhead) |
| Copy / paste | Cmd-C / Cmd-V | Cmd-C / Cmd-V (3p) | Cmd-C / Cmd-V (insert Shift-Cmd-V) |
| Paste attributes | Option-Cmd-V (adjustments) | unconfirmed | Opt-Cmd-V |
| Duplicate | — | unconfirmed | Shift-Cmd-/ |
| Select all / none | Cmd-A / Shift-Cmd-A | unconfirmed | Cmd-A / Shift-Cmd-A |
| Save | — (autosave) | unconfirmed | Cmd-S |
| Export | — (File > Share > File) | unconfirmed (shortcut panel) | Cmd-M |
| Frame step back / fwd | Left / Right | Left / Right | Left / Right |
| Previous / next edit | Up / Down (prev / next clip) | Up / Down (3p) | Up / Down |
| Go to start / end | unconfirmed | Home / End (3p) | Home / End |
| Zoom in / out | unconfirmed | Cmd-= / Cmd-- (3p) | = / - |
| Zoom to fit | unconfirmed | Shift-Z (3p) | \ |
| Mark in / out | R-drag (range) | I / O (3p2) | I / O (clear Opt-I / Opt-O / Opt-X) |
| Add marker | — | unconfirmed | M |
| Snapping toggle | — | N (3p) | S |
| Magnet / ripple mode | n/a (always magnetic) | P main track magnet (3p) | Ripple Edit tool B |
| Linkage toggle | — | ~ (3p) | Link Cmd-L |
| Detach audio | Option-Cmd-B | Shift-Cmd-S (3p) | — (Unlink) |
| Speed | Speed button (reset Option-Shift-R) | unconfirmed | Cmd-R; Rate Stretch R |
| Add cross dissolve | Cmd-T | unconfirmed | Cmd-D (audio Shift-Cmd-D) |
| Full screen | Shift-Cmd-F | Cmd-Ctrl-F (3p) | Ctrl-` |
| Mute clip | Shift-Cmd-M | unconfirmed | unconfirmed |
| Record voiceover | V | unconfirmed | unconfirmed |
| Precision / trim editor | Cmd-/ (clip trimmer Cmd-\) | — | Trim mode (key unconfirmed) |
| Tools (select / razor / slip / slide / roll) | — | unconfirmed | V / C / Y / U / N |
