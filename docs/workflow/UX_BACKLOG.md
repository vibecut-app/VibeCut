# UX backlog

Status: done (with test) / open / needs sarah.

## W01 Hand edits survive the quick fixes — done
- Expected: a rule that re-cuts the whole video plans around what she changed
  by hand, as it does around a locked scene, and says it did.
- Built: turns from `/api/ops` and `/api/range` are `hand` (persisted);
  `board.hand_touched` lists the shots and captions changed by hand since the
  last new cut (a Make or another story starts over); `quick.py` and
  `brief.length_ops(mine=)` skip them; her own transitions stay through "Too
  chaotic"; the reply adds "The 1 shot you changed by hand stayed as you left it."
- Test: `tests/test_hand_edits.py` (each against a control without her edit).
- Limit: moving a whole clip in or out on the piles and the Watch screen's
  scene words are not marked as hand.

## W05 Another direction asks first — done
- Over hand edits, "Try another direction" answers with "This tells your
  clips another way and replaces the whole cut, including the 1 shot you
  changed by hand" and two buttons, Replace it / Keep my cut. Without hand
  edits it acts at once as before. Same test file.

## W02 Reload while reading — done
- Session carries `reading` (the open project's running import); the page
  picks the progress back up. `tests/test_reading_resume.py`; seen in the app
  (after a reload: "Reading clip 1 of 4…", then 3 of 4).

## W03 A clip whose file moved — done
- Kept on the project (was dropped and saved without it), named in an amber
  line at the top ("Can't find clip.mp4, so its shot shows black and can't be
  exported"), Find it opens a picker; `POST /api/clips/{id}/relink` takes a
  file only if its length (±1%) and size match, else says both lengths.
  Start over and closing forget the list; adding the file again clears it.
  Hosted copies don't show server paths. `tests/test_missing_clips.py`; seen
  in the app (wrong file refused with its reason, right file clears the line).

## W04 Black Watch on arrival — not reproduced (2026-12-17)
- Re-walked: Watch showed the picture within 3 s every time; the black frame in the baseline was the first clip still loading. Left open at P3 to look at on her Mac with real 4K clips.
## W06 Two meanings of "Left out" — needs sarah (wording she chose)
## W07 Must-use / never-use / favourite clips — sarah: Not now (2026-12-17). Make stays as it is; Kept / Left out on Clips is the way.
## W08 Export file name — done (iteration 2)
- The Export dialog has a File name box filled with the video's own name (`GET /api/export/name`); a typed name names the file (`ExportReq.name`, made safe by export.create), blank = the video's. The other frame stays in Share after the export. `tests/test_export_name.py`; seen in the app.
## W09 Home "Continue editing" on an empty film — already handled
- Home shows the newest film that has clips (`Projects.tsx`); an empty one only when no film has clips. The baseline saw a film whose clips were still being read.
## W10 Phone width, AI Edit double send — open (from 12-14 QA)
