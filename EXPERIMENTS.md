# Experiments

Model training and evaluation runs. The taste model's own history is in
`taste/README.md`; the learned cut point in CLAUDE.md "Where to cut".

| Date | What | Data | Result | Status |
| --- | --- | --- | --- | --- |
| 2026-10-21..24 | Taste model (logistic, real vs damaged) | 50 long / 20 creators; 37 shorts / 17 | 92% / 87% on unseen creators | In Make |
| 2026-11-19 | Where to cut (conditional logit) | 87 vlogs / 32 creators | cut out 56.9% vs rule 54.6% (+0.6..+4.0); cut in not trusted | Cut out in Make |
| 2026-12-03 | Taste network round one (numpy net) | same | level with the logistic model; < 50% on unseen damage types | Not in Make |
| 2026-12-03 | Song chooser (taste/musicfit) | made-up pros only | 84% vs rule 62% on synthetic | Untrained on real vlogs |
| 2026-12-06 | Clipped-master detector (music.clipped_rate) | 127 library songs | ranges 0 to ~235 tops/min at 16 kHz; sine 0, clipped sine 26,400 | Ranking signal (priors CLIP_*) |
| 2026-12-06 | Stretch a short's shots to reach its length (SHORT_STRETCH_MAX) | london, 31 clips | reached more seconds but broke test_make / test_tastepick and held shots past the short's pace | Rejected; fixed the picker's floor and look-alike lines instead |
| 2026-12-06 | ffmpeg alimiter after loudnorm | london wide | true peak got worse (+2.8 dBFS) | Rejected; measure the encoded file and turn it down whole |
| 2026-12-06 | File critic (taste model on the export) | london short / wide vs 50 / 54 pro descriptions | short -2.38 (above 20% of pros), wide -1.1 (above 6%) | Benchmark metric |
| 2026-12-07 | Short cut lengths: half-beat grid vs make.loosen (scene changes on the beat, shots by stillness) | london short, critic | -2.38 -> -0.84 (above 20% -> 28% of 50 pro shorts); lengths_on_grid 1.0 -> 0.41 | loosen in Make |
| 2026-12-07 | Loudness: one-pass loudnorm + peak cap vs measure + gain + lookahead limiter | london wide | -15.8 LUFS / -2.0 dBTP -> -14.4 / -1.4; a limiter without hold made the file check's flat-top notes jump 2 -> 9 | limiter with HOLD_S 30 ms |
| 2026-12-07 | Short scene changes: Hype's swipe vs a plain cut | london short, critic | -0.84 -> -1.38: the reader missed the swipes' cuts in cycle 3 (16 joins read vs 22), so the two scores aren't comparable | Plain cuts in Make (pros' shorts: effects at a median 0% of joins); critic needs a swipe reader |
| 2026-12-07 | L cut turned J whenever the next shot had footage | london wide | music heard 81.5% -> 77.8%: one 0.5 s pre-lap brought a -4 dB street over a -25 dB room | Only when the next shot is at most 6 dB louder (SWAP_LOUDER_DB) |
| 2026-12-07 | AAC overshoot: whole turn-down vs a dip where it rings | london wide mix (-1.6 dBTP WAV, +0.1 in AAC) | whole: -15.7 LUFS; dip: -14.4 LUFS, -1.7 dBTP | dip |
| 2026-12-07 | Critic reader with a swipe detector (style._wipes) | london wide c4, short c3 vs c4 | wide -3.29 -> +0.83 (above 11% of pros, best yet); short with swipes -0.76 vs without -1.38, same edit | Swipes kept in shorts; cycle 4's plain-cut rule taken back |
| 2026-12-07 | Taste network round 2: unseen-damage test with opposites held out together | 50 long / 20 creators, 37 shorts / 17 | known damage net 91% vs old 93% (long), 85% vs 85% (shorts); new damage 58% vs 53%, 51% vs 51% (was 48/40, 45/38 with the leak) | Test fixed |
| 2026-12-07 | Round 3: distance from the pros' middle for every reading (`typical`) | same | new damage 53% (long), 52% (shorts): no gain | Off |
| 2026-12-07 | Same clips, PYTHONHASHSEED 1/2/3; two full exports | london short + wide (plan), short (export) | one edit_sig per format; exports byte-identical; test_make varied only because its fixture noise was unseeded | Make is repeatable; fixtures seeded |
| 2026-12-07 | 8 damaged copies of the benchmark exports (black, stuck, 4 frames late, repeat, clipped, +6 dB, -8 dB, dropout) | london short + wide | file check 6/8 -> 8/8 after the night-black and repeat fixes; critic lower on 0/8 (short), 4/8 picture-only (wide) | File check gates damage |
| 2026-12-07 | Baselines: even cut in filming order, another song; Make with teaser off, beat sheet off | london short + wide | Make < even cut on both judges; = other song; beat sheet off 7.74 vs 3.04 (wide), teaser off 2.64 | Beat sheet default kept pending more shoots |
| 2026-12-07 | Beat sheet order inside a chapter: flow over the whole chapter, no payoff hold, filming order, first-filmed opening + payoff last | london wide | 2.93 / 3.04 / 2.70 / 3.22 vs 3.04 (critic); network 5.2 / 5.01 / 6.02 / 5.48 vs 5.01; even cut 6.53, scene grammar 7.74 | None kept: the order isn't the gap; switches taken out |
| 2026-12-07 | A montage clip's own cuts (inner.py): window inside one piece; ends off slivers < 0.5 s; scene rounds up a phrase only past half a phrase; slack shared across shots | london wide | one piece -2.43, + half-phrase 0.64, no slivers 1.83, half-phrase alone 2.85, sharing alone 3.14 vs 3.04 (critic); network 1.4 / 3.61 / 4.46 / 5.06 / 5.02 vs 5.01 | Sharing kept; montage rule off by default (VIBECUT_INNER=1); half-phrase not kept |
| 2026-12-07 | Short vs its even cut: which readings differ | london short | run_then_hold +1.61, opening_hold +1.29, order_dur +0.93 for the even cut; far_rhythm_spread -1.63 against it; the run is the reader splitting one clip, the hold is inside the pros' range | No change; bench.compare built to decide beat sheet vs scene grammar on more shoots |
| 2026-12-07 | Critic: pros read with only the file's readings (like for like) | london wide, 54 pros | grammar_kind pros' middle 1.78 -> 1.28, grammar_role 1.85 -> 0.01; above-share scenes 52 -> 63%, beats 17 -> 19%, even 41 -> 44% | Kept in bench/critic.py (score unchanged) |
| 2026-12-07 | No two held shots side by side in a scene (vlog.alternate; seconds to the others, else whole beats off) | london wide, scene grammar | 8.35 -> 6.85, network 7.49 -> 6.58, grammar_kind 0.59 -> 0.54, length 57.8 -> 53.8 s | Off (VIBECUT_ALTERNATE=1) |
| 2026-12-07 | Wide grammar_kind remainder: token shares, pros (like for like) vs ours | london wide, 54 pros | kinds level by construction (motion thirds); ours holds mid-motion shots more (plain-held 19% vs 6%) and moving ones less (move-held 3% vs 9%), held-held pairs 10% vs 4% | No change: 31 shots on one shoot can't separate this from chance, and the one rule tried on it (cycle 13) lost; needs a second shoot |
