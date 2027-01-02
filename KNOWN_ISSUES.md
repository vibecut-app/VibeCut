# Known issues (open)

1. **Captions need a browser to export.** The browser draws caption
   PNGs; the server has no drawtext. The benchmark drives a headless
   Chromium (`--ui`); a server-only path without one exports no words.
2. **ffmpeg 6 colour**: exports now work, but colour can be off by up to
   ~10/255 on some clips (test_export_colour); exact colour needs ffmpeg
   7+. Her Mac (Homebrew) is unaffected.
3. **A short of a thin, mixed shoot is ~17 s, not 60** (31 Live Photos
   over three weeks): the short's pace (0.7-1.2 s a shot) and look-alike
   rules leave that much; stretching shots to fill was tried and rejected
   (EXPERIMENTS).
4. **Song masters with clipping** still crackle slightly when chosen
   (3 notes on the short); they rank last but aren't excluded when nothing
   else fits. Since cycle 38 such a song is mended before it goes under the
   edit (`music.declip` through `audiomix.song`, from `DECLIP_FROM` 3 tops a
   minute): on the worst library master (Aquatic Vision, 215 a minute) the
   levelled AAC file's cut-off tops went 641 -> 238 in its first minute;
   fewer, not none (an MP3's flat tops ripple, so some aren't found).
5. **A looped song** repeats a stretch on its bar lines; musically fine for
   beds, audibly repetitive for songs with lyrics or a strong melody over
   long videos. Looping is a fallback, penalised in ranking.
6. **Placeholder modules** in live paths: `vibes.py` stores a
   `deep_learn.from_style` "blueprint" with fixed values. Others unused.
7. **Mac-only readings** (faces, labels, sound classes, speech, places):
   on Linux the rules fall back; a hosted version picks worse moments.
8. **The file critic is the taste model** (`bench/critic.py`), trained on
   87 pro vlogs vs damaged copies: a first measure, not a judge of beauty.
   On Linux it reads without Vision, which lowers label-based readings.
9. **AI paths never run live** (story editor, chat, Director AI, self-check).
10. Pre-existing on main: test_dna's "cut, look and music all there".
11. Every threshold not read from data is a prior (CLAUDE.md).
12. ~~Make differs run to run~~ (closed, cycle 7): Make is repeatable. The
    same clips gave the same edit under three hash seeds (short and wide)
    and two exports of it were byte-identical. What differed was the test
    clips: ffmpeg's `anoisesrc` and `life` sources pick a random seed each
    run unless given one; the test fixtures now pass `seed=7`.
13. **The wide vlog's grammar readings sit far from pros'** (critic:
    grammar_kind, grammar_role, order_kind), partly because Vision is
    missing off the Mac.
14. **The file check's flat-top rule is looser under FLAT_HIGH** only by
    span; a clipped song master quieter than 0.85 with a wobbly top can be
    missed (the song's clipping is measured at ingestion instead).
    Accepted (cycle 39): on the library's 127 songs the looser rule would
    find 2 more of 6 clipped masters but call 3 of 121 clean ones cut off,
    and clipped masters are mended before the mix since cycle 38.
15. **A whip pan that ends on a new picture reads as a join** (style._wipes);
    the pros' descriptions were read before the swipe reader, so a pro's
    rare slide was missed there (taste/descriptions not re-read: the videos
    are on her Mac).
16. **Phone clips leave no room for sound carries**: 10 of 11 L cuts in the
    wide benchmark still become cuts (shot used to its last frame and the
    next from its first, or the next much louder).
17. **A lone crest under FLAT_HIGH is not called cut off** (FLAT_NEAR_S):
    a single clipped crest in a quiet passage would be missed; clipping
    repeats, so a clipped source is still found. Accepted (cycle 39, the
    numbers under 14).
18. **Neither taste model generalises to damage it wasn't shown**: 51-58%
    on unseen creators with an unseen kind of damage (50% = chance). Both
    learn the damages they're taught; real weaker vlogs and her marks (Mac
    only) are the data that could teach taste beyond them.
19. **The critic's "above x% of pros" compares with the pros it was trained
    on**, so the pros' scores are flattered; the network's more so (it fits
    them more closely). Compare a file with an earlier file, not with the pros.
20. **The critic can't be trusted to tell a broken file** (cycle 8,
    `bench/negatives.py`): on the short, none of the eight damaged copies
    scored lower (a black stretch reads as an extra cut, which it likes);
    on the wide, the four picture damages did (3.04 -> -0.13..1.89) and the
    four sound damages didn't move it (it reads no level or clipping). The
    file check caught 8 of 8 on both.
21. **A repeat of the same clip** (cycle 37, fixed): the same clip shown
    twice was taken as the edit's (a teaser glimpse), so a file that pasted
    other seconds of that clip went unseen; and `rendered.repeats` compared
    every third frame only with every third frame, so a repeat whose
    distance wasn't a multiple of three frames was missed altogether. Now
    each sample is compared with every earlier frame, and the same clip
    twice is the edit's only within `SAME_SECONDS_S` 0.5 s of its own
    seconds or where the clip itself looks the same at both moments
    (`SAME_VIEW_RMS` 4, a tripod). Two Live Photos of one view a moment
    apart could still read as a repeat (`REPEAT_RMS` 2.0 is a prior).
22. **Make doesn't beat a plain cut on the London shoot** (cycle 9): Make's
    own shots cut even and in filming order score higher on both judges
    (short 0.36 vs -0.72, wide 6.53 vs 3.04). On the wide the beat sheet's
    reorder is the cost; the short's gap (1.1 points on a pros' range of
    24) rests on single readings (one held shot, the opening hold).
    Cycle 12: the short's gap is the reader's run of pieces in the first
    clip (a montage-like Live Photo) and an opening hold that is within the
    pros' range; nothing in Make to change for it on this shoot.
23. **A clip that is already a montage is cut like one shot** (cycle 11):
    the index reads about a frame a second, so a clip holding its own cuts
    (London's 78e8baa9: 20 in 14 s) is one shot to Make, and a window may
    start or end on a 0.2 s sliver of one of its pieces. `inner.py` reads
    them (hard cuts at full rate, cached) and `VIBECUT_INNER=1` keeps the
    window's ends off slivers, but both judges scored the edit lower with
    it (1.83 vs 3.14), so it is off. Needs a second shoot with such clips.
24. **ffmpeg 6's `gradients` source is not repeatable** (cycle 15): with or
    without a seed, one thread or many, it draws a different picture every
    run, so a fixture built from it is a different file each time.
    test_tutorial's host now uses a fixed colour wash (`geq`), same file every
    run, and stopped failing one run in four under load. Nine other tests
    still build clips from `gradients` (test_make, test_dna, test_songs,
    test_show, test_recipes, test_profile_start, test_prefer, test_habits,
    test_director): none has flipped on GitHub so far; if one does, this is
    the first suspect.
25. **The plan's reading and the file's disagree** (cycle 17): the editor
    pass raised the taste model's score of its board (`describe.from_board`)
    from -4.47 to +0.40, and the same edit rendered and read from the file
    (`describe.from_video`) fell from 8.35 to 4.58. Anything that picks
    versions by the board's score (the editor pass, tastepick's versions)
    may be choosing on a reading the viewer never sees. The pass is off.
    **Cycle 18, mostly found and fixed**: the plan's motion came from the
    index's one reading a second (change against a frame a second earlier),
    which on the London edit ranked the shots in no relation to the file's
    frame-to-frame motion (rank correlation -0.01), and the plan didn't know
    the montage clip's own cuts (24 shots read, 31 in the file). Read like
    for like, the plan scored 4.43 against the file's 8.35; with each clip's
    frame-rate motion and own cuts (`inner.reading`, `describe._fine_track`)
    it scores 9.2. With it, the editor pass costs the file 0.9 (scene
    grammar) and 0.7 (beat sheet) instead of 3.8 and 3.5, still a loss, so
    it stays off. What's left: the plan carries words and music the file's
    reader (no OCR, no sound classifier here) can't see, so the plan and
    the file still move apart on any change that touches them; the swipes
    are drawn motion in the file and none in the plan (emulating it didn't
    bring the two closer, so it isn't).
    **Cycle 19, the shots and joins now agree**: the file still split shots
    the plan didn't (a jump at 7.67 s, cuts at 8.2 and 9.9 s, a dissolve at
    25 s): a vertical clip filled into a wide frame shows about a third of
    its height, zoomed, so its own movement crosses the file reader's cut
    threshold where the whole clip's doesn't. The plan is now drawn at the
    file reader's 48x27 as the file shows it (each shot's crop at its aim,
    or its bars; the blends with their handles, the swipe's slide and smear;
    dips and fades) and read by the file's own reader (`joins_of`,
    `_motion`). On the cycle 18 edits: 31 shots against the file's 31 (was
    27), joins the same but the dissolve (read as two), and the editor
    pass's effect read the way the file reads it (plan -0.10 against file
    -0.91; before, plan +1.97). Left: one jump cut the plan misses, the
    words and music the file's reader can't see here, and the read is
    slower (about 1.3 s an edit), which starves the editor pass's 6 s.
    **Cycle 20**: the read is quick again (the swipe and dissolve finders
    remember each window's verdict by its pixels, `style._SEEN`: a copy of
    the edit changed in one shot reads in about 0.36 s, exactly as read
    fresh), and the editor pass is on by default with a 15 s budget: on
    London it raises the file on both judges. Left: one shoot only; the
    words and music the file reader can't see here.
26. **Music under loud phone sound sits at the benchmark's edge** (cycle 21):
   on the London wide beat sheet the song is in the file everywhere it
   should play, but under the clips' own street sound (music 0.5 against the
   clips at 1.0) five 2 s windows correlate only 0.08-0.29 with it, under the
   gate's 0.3. Without the editor pass 81.5% of windows hear it, with it
   78.6% (one window: the same loud shot falls across one more window), so
   that run fails the 80% gate. The pass changes no sound; whether music
   should sit higher under loud clip sound is a mix question for a shoot
   with more than one loud place (TASKS next 0).
   **Cycle 22, fixed**: the cause was the clips' own sound, 34 dB apart on
   London (a room at -44 dB, a street at -10). A vlog Make now turns a loud
   place down to the edit's middle place sound + 3 dB, never turns one up
   and leaves talk as filmed (`vlog.place_levels`, `VIBECUT_PLACE=0` = off).
   The song is now heard in 96-100% of windows on every vlog.
27. **A vlog's cuts sit on the beat more than the pros'** (cycle 22): with
   the song audible, the file reader finds the beat (before, street sound
   hid it) and reads 31-41% of shot lengths as whole beats against the
   pros' 18% (`lengths_on_grid`), so the same edits score lower (wide
   scenes 12.02 -> 10.79, beat sheet 6.71 -> 6.19, tall 5.74 -> 4.96). The
   shorts were loosened in cycle 2 (`make.loosen`); a vlog's shots inside a
   scene are not (TASKS next 0).
   **Cycle 23**: the excess is the teaser, not the scenes. Every glimpse is
   a whole number of beats (4-6 glimpses of exactly 1.17 s); the body's
   lengths sit near chance (a ±0.04 s window on a 0.29 s half-beat is 27%
   at 102.7 BPM). Loosening the glimpses (`vlog.loosen_teaser`, the teaser
   still whole beats in all) took the grid share down (beat sheet 31 ->
   25%, scene grammar 41 -> 14%) but the critic read the varied glimpses as
   swinging lengths (`rhythm_alternation`), so it is off by default
   (`VIBECUT_TEASE_LOOSE=1`). Open: the critic's grid reading counts a
   teaser's even glimpses as a metronome while its alternation reading
   rewards them; which the pros' teasers do is unmeasured.
   **Cycle 24: mostly the critic's.** The pros' tempo is read for 2 of 54
   long vlogs (their music sits under talk), so their 18% was measured on
   the fixed 0.5 s grid, where chance alone is 16%; ours, once the song
   was heard, on its 0.29 s half-beat, where chance is 27%. The reading is
   now the share above chance (`taste/model.py`), both judges retrained
   (long 93% / 35%, short 87% / 26%, network 91% / 56% and 85% / 51%: level).
   Every London file reads about +0.5 higher; the loosened teaser still
   loses. Pros' openings are a run of quick shots of uneven length (median
   9 shots of 1.6 s, spread 0.57 of the mean, not quickening), ours are
   even: unlike them, but the critic doesn't count it against us.

28. **A vlog's holds read movement from the index** (cycle 25, fixed): the
    holds (`vlog.stillness`, the scene's rest, the fill order) followed the
    index's one-a-second activity, which ranks London's shots only loosely
    like the frame-rate reading (rank correlation 0.34). Its 10-17 s clips,
    three of them steady, read as half-way to a walk and were cut to
    1.3-2 s; lengths sat at 1.5-3 s (rhythm_spread 0.60 vs the pros'
    0.86, the critic's biggest gap). Now `vlog.read_motion` ranks each
    shot's frame-rate motion (inner.py, read before planning) onto the
    index's scale; a montage clip keeps the index's reading, one unread
    clip = all index (`VIBECUT_FINE_HOLD=0` = the index). Still open: on a
    thin shoot the fill to the promised length hands most shots their whole
    clip, so lengths follow the footage (an 8 s fill cap lost; sharing the
    fill by stillness changed nothing on London).

29. **Few jump cuts on b-roll-only shoots** (cycle 26, open): pros' long
    vlogs join 19% of shots inside one take, London's Make 3%. Telling a
    still clip in two pieces (`vlog.jump_cuts`, off by default) was read as
    jumps by the file (9%) but scored lower on both judges (wide beat sheet
    7.57 -> 6.96, network 8.09 -> 6.19). The rough cut keeps about what a
    shot shows, so the second piece has to come from past its window.
    Cycle 27 measured where the pros' jumps sit (104 described vlogs,
    1,838 jump joins): 44% talk on both sides, 56% not, 28% neither talk
    nor a face. Their quiet b-roll jumps sit on quick pieces (0.9 s median
    against 1.8 s for their other quiet cuts), often in runs of 2-5. Telling
    a long London take as such a run (`vlog.jump_runs`, `VIBECUT_JUMP=2`)
    lost harder (7.57 -> 4.71 / 4.34): the run's quick pieces flatten the
    spread and break the alternation the critic counts. Still open; likely
    a shoot with more long takes (walks, views) or with talk is needed.

30. **The shipped file's peak guard tried once** (cycle 26, fixed): cycle
    25's default wide edit came out at +0.2 dBTP, a hard fail the cycle 25
    report missed. `audiomix.ship_peak` dipped the overshoot, then turned
    the whole sound down once by what it measured, but the AAC rings
    differently at each level. It now measures again after each turn-down
    (`SHIP_TRIES` 4, `SHIP_MARGIN` 0.05 dB): the same edit ships at
    -1.4 dBTP, -14.6 LUFS, scores unchanged (7.57 / 8.09).
    `tests/test_ship_peak_retry.py`.

31. **The music job said "done" before its turn was on the edit** (cycle
    27, fixed): GitHub's python check failed on 7aefd14 (test_bed: "the bed
    lands as its own turn", music null) and passed on the next push. The
    bed job set its stage to done, then the app added its turn; a reader in
    between saw done with no music, which a loaded CI runner hit. The job
    now reads "looking" until the turn has landed (`bed.Job.landed`);
    `tests/test_bed_landed.py` holds the landing open and fails on the old
    code.

32. **A shoot of only short clips made nothing** (cycle 28, fixed): a wide
    or tall Make refuses shots filmed under `vlog.MIN_PICK_S` 1.5 s, so 31
    clips of 0.8 s (a phone of Live Photos and quick grabs) ended in "none
    of the clips had a moment worth keeping". When the vlog plan is empty it
    now plans again down to `select.MIN_SHOT_S` and says the shots are quick
    (31 x 0.8 s -> 10 shots, 8.5 s, no hard fails; `tests/test_short_clips.py`
    fails on the old code). Cycle 29: the fallback's seats were counted for
    vlog holds (~2.5 s), so quick shots filled a third of the 28 s asked;
    it now asks again for more moments (`make.QUICK_ASK_MAX` 4x a round,
    one moment a clip still): 22.1 s, 26 shots, no hard fails, critic
    1.34 -> 4.46. The four-clip case was 8.5 s of 14.2 s filmed: one
    usable clip fell under the fixed quality floor (`select.floor_of`).
    Cycle 31: a shoot of `THIN_SHOTS` 5 moments or fewer has no floor, so
    all four play (9.1 s). The hook holds 3 s of a 5.4 s clip; holding it
    longer (cycle 32, `VIBECUT_FILL_HOOK=1`) lost on both judges, so it
    stays as it is.
    The teaser on such a shoot shows its glimpses' seconds again (no clip
    has seconds to spare, `make.teaser` takes the middle by design);
    `bench.e2e` counts that as `teaser_seconds_again`, not a repeat.
33. **The peak guard turned a whole file down for one moving spike**
    (cycle 33, fixed): the dark-clips case as a vertical vlog came out at
    -16.4 LUFS for a -14.1 mix. The first dip fixed the two 50 ms windows
    where the AAC rang over -1 dBTP, but the new encode rang at a third
    spot (+1.1 dBTP), and the guard then turned the whole sound down
    2.15 dB. Now `audiomix.ship_peak` dips the new spot too, up to
    `SHIP_DIP_TRIES` 3 more times, and only then turns the whole sound
    down: the same edit came out at -14.2 LUFS, -1.3 dBTP.
    `tests/test_ship_peak_retry.py` (the moving spike fails on the old
    code). The four other vertical cases needed no change.
34. **The editor pass's result depends on the machine's speed** (cycle 33;
    benchmarks fixed in cycle 34, the app still on time): it stops at `BUDGET_S` 15 s, not after a number of tries. After
    this sandbox restarted, the same London first cut (-6.46 on the plan)
    got 31 tries instead of 57 and kept 2 changes instead of 3: 6.93 /
    7.71 against the 7.57 / 8.09 baseline, with no code on its path
    changed. Cycle 34: `VIBECUT_AGENT_TRIES=N` stops the pass after N
    changes read instead of after `BUDGET_S`; at 57 the slower sandbox made
    the cycle-30 edit exactly again (70405083cdd7, 7.54 / 8.10, 24 s of
    reading). Benchmarks with the pass on use 57. The app keeps the time
    budget, so a slower Mac still tries fewer changes.
35. **A byte copy of a clip could be used beside its original** (cycle 40,
    fixed): the hard case "repeated" cut wide with the scene grammar
    (`VIBECUT_BEATS=0`) used one of its copies (the shoot itself holds two
    identical uploads). The rough cut's duplicate check compares pictures,
    and a talking pair is kept as a retake; off the Mac the level-only talk
    reading calls most clips talking, so the copy stayed. Now a clip whose
    file is the same bytes as an earlier one (size + a hash of its first
    MiB, `cut._digest`) is left out as "the same file as …" whatever is
    said in it (`reject` code `copy`). The case then made the corrupt
    case's edit (24 shots, 12.48, no hard fails). `tests/test_copies.py`.
36. **No score here says a video is good to watch** (2026-12-31,
    `bench/critic_audit.py`). The taste model tells a real cut from a broken
    copy (93 / 86%); between two real vlogs it agrees with an outside judge
    54% (long) and 49% (short) of the time on creators it never saw, a coin.
    That judge (GPT) in turn mostly counts cuts. There are no labels by
    people. What would settle it: about 100 "which would you rather watch?"
    pairs answered by a few people, pace-matched, both ways round. Until
    then a critic score ranks nothing by itself; read `bench/quality.py`
    beside it.
37. **The hand-edit evidence is one person's one day** (2026-12-31). The
    stops rule and the shake scale were chosen on it (the scale also on what
    real footage measures). The 40 draws show the gain isn't one lucky clip;
    they can't show it holds for somebody else. A second hand edit of a
    known shoot is the test.
38. **Two of six known windows still start elsewhere than hers.** The
    rough cut now keeps her seconds; which of them a shot uses is still the
    busiest second (same seconds 0.37 of 1). Six windows are too few to
    learn from.
39. **Off the Mac most retakes get through** (2027-01-01). `lookalike.py`
    finds 3 of the 26 pairs Apple's print calls the same on 145 of her
    recordings (none wrong). Telling a retake from a neighbour needs a
    picture model that runs on Linux; the taste work's SigLIP is the one
    we already have, and the app is numpy only by decision.
40. **Fixed 2027-01-02: the planner's reasons were not part of the edit.**
    They are on the board now and every later step is held to them
    (`web/backend/intent.py`, `tests/test_intent.py`).
41. **Nobody has seen a real model write these reasons** (2027-01-02). The
    request and the checks are tested on answers written by hand. Whether a
    model names the right moment, or calls everything a "moment", needs one
    paid run.
42. **A plan can still be right about the footage and wrong about the
    video.** What is protected is what the planner said, not what is good: a
    bad reason is now held as firmly as a good one, until she changes it.
43. **"Stock line" is a list of English phrases** (`intent.STOCK`), set by
    eye. It misses other languages and will sometimes drop a line somebody
    meant; the Make turn's record says which lines went and why.
44. **The reasons have no page yet.** `GET /api/intent` has them and the
    record of changes; the app shows only what a step was refused, in the
    turn's own "skipped" lines.
45. **A reel, a vibe or a saved style still switches the AI editor off**
    (`make.start`), so those videos carry only the rules' own reasons.
