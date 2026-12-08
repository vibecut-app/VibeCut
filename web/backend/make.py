"""The one pipeline: clips in, a finished video out, on the main path.

Why this exists (2026-10-17): the default path grouped clips by time, place
or subject, played them in filming order and asked for music afterwards --
a timeline, not a video -- while the engine that makes the video the
creator actually asked for (hero shots, a hook, cuts on the beat, music
with a drop, words that say something) lived only under "Build a short
from reference reels". This module makes that engine the default. Remix
becomes the case where references are given; without them the fingerprint
is a prior for the frame picked (PRIOR), so "Make my video" always means
the same thing: the strongest moments, in a shape, on a beat, with words.

What happens, as one undoable turn that lands when it's ready (a job, like
a Remix; the dialog shows where it is):

1. A **fingerprint**: the references' (remix.fingerprint) or the frame's
   prior -- shot length by pace, a hook, a length from the format.
2. The **moments** (remix.plan_shots -> select.choose, worth-ranked, judged
   by Claude from one frame each when there's a key).
3. **Music** (bed.candidates: own folder, Openverse, else the pack) picked
   for the edit's tempo and arc; every shot becomes whole beats; the track
   starts so its drop lands at the end of the hook.
4. The **board**, the **music**, the **look** and the **words** (a title,
   one line per stop) as ops. Levels follow the frame: a short rides on
   the music, a vlog keeps its own sound up front and ducks under talking.

Nothing is rendered here; the preview plays the board and export writes
the file. Every number in PRIOR is a guess until the creator says otherwise.
"""

from __future__ import annotations

import math
import os
import sys
import threading
import time
import uuid

from cutgrammar import music as mu

from . import audiomix, beats, bed, chrono, habits, house, inner, oai, places, remix, select as sel, sfx, story, storyboard as sb, tempo, timeline, vlog

# Shot length and hook by frame and pace: since 2026-10-24 the house style
# (house.py: what the good vlogs measured) sets them; PRIOR keeps only each
# frame's length cap, and its old guesses are what a checkout without
# taste/'s files falls back to. A short is cut like a reel, a vlog (tall or
# wide) like the vlogs people love (vlog.py).
PRIOR = {
    "short": {"median": {"fast": 0.7, "balanced": 0.9, "calm": 1.2}, "hook_s": 1.5, "max_s": 60.0},
    "tall": {"median": {"fast": 1.8, "balanced": 2.5, "calm": 3.2}, "hook_s": 2.5, "max_s": None},
    "wide": {"median": {"fast": 1.8, "balanced": 2.5, "calm": 3.2}, "hook_s": 2.5, "max_s": None},
}
CURVE = [1.15, 1.0, 0.9, 0.9, 1.05]       # shots shorten through the middle, the ending breathes [prior]
SPREAD = (0.6, 1.5)                        # shot-to-shot variety around the median (p10 / p90 of the median)
# Levels by frame [prior]: a short rides on the music (Remix's levels); a
# vlog's own sounds stay up front (the bed's).
LEVELS = {"short": {"gain": remix.MUSIC_GAIN, "original": remix.ORIGINAL_GAIN},
          "tall": {"gain": audiomix.MUSIC_GAIN, "original": 1.0},
          "wide": {"gain": audiomix.MUSIC_GAIN, "original": 1.0}}
def agent_on() -> bool:
    from . import agent
    return agent.enabled()


STAGES = {"choosing": "Choosing the moments…", "music": "Finding music and its drop…",
          "words": "Writing the words…", "editing": "Watching it back and tightening the cut…",
          "checking": "Checking its own edit…", "landing": "Putting it on your timeline…",
          "done": "Done", "error": "Failed"}


def fingerprint(fmt: str, pace: str, seconds: float, styles: list[dict] | None = None,
                vibe: dict | None = None) -> dict:
    """The shape the edit should take: a chosen vibe's (vibes.py), else the
    references' when there are any, else the frame's prior. `seconds` is
    the length the brief asked for."""
    fmt = fmt if fmt in PRIOR else "tall"
    pace = pace if pace in bed.PACE_BPM else "balanced"
    if styles or vibe:
        fp = dict(vibe) if vibe else remix.fingerprint(styles)
        if PRIOR[fmt]["max_s"]:
            fp["duration"] = round(min(fp["duration"], PRIOR[fmt]["max_s"]), 1)
        fp["refs_used"] = True
        return fp
    p = PRIOR[fmt]
    dur = float(seconds)
    if p["max_s"]:
        dur = min(dur, p["max_s"])
    hs = house.recipe(fmt, pace)
    if fmt == "short" or not hs["house"]["n"]:
        # a short stays cut like a reel: on the creator's shoot the house's
        # short numbers put every cut on the beat and scored lower than the
        # reel prior (design/eval/house_style.py, 2026-10-24)
        hs = {"median_s": p["median"][pace], "curve": list(CURVE), "spread": SPREAD, "hook_s": p["hook_s"],
              "house": {**hs["house"], "group": house.GROUP.get(fmt, "long")}}
    return {**hs, "bpm": bed.PACE_BPM[pace], "arc": "builds", "energy": None, "bright": None,
            "duration": round(max(15.0, dur), 1), "vertical": fmt != "wide", "refs": 0, "refs_used": False}


def _copy_plan(plan: sel.Plan) -> sel.Plan:
    from . import tastepick
    return tastepick.copy_plan(plan)


def with_sounds(made: list[dict], clips: dict[str, dict], mx: dict | None, fmt: str, fp: dict) -> list[dict]:
    """Transition sounds (sfx.py) on the turn's set_music, placed on the board
    the turn makes (its look's joins and the flash included). Returns them."""
    m = next((op for op in made if op.get("op") == "set_music" and op.get("track")), None)
    if m is None:
        return []
    from . import board as bd, tastepick
    board = tastepick.board_of(made, bd.Catalog.from_clips(list(clips.values())))
    items = sfx.place(board, clips, mx, is_vlog(fmt, fp)) if board else []
    m["sfx"] = items
    return items


def is_vlog(fmt: str, fp: dict) -> bool:
    """A tall or wide video not copying a reel is cut as a vlog (vlog.py)."""
    return fmt != "short" and not fp.get("refs_used")


def taste_text(profile: dict | None, rules: str = "") -> str:
    """The creator, in their own words, for the prompts that choose and
    write (llm.rank_shots, llm.day_phrases): what they make, the feeling
    and pace they want, what to avoid, then the rules they confirmed
    (preferences.for_model). Empty when nothing was said."""
    p = profile or {}
    lines = []
    if p.get("name") or p.get("handle"):
        lines.append(f"The creator: {p.get('name') or p.get('handle')}" + (f" ({p['handle']})" if p.get("handle") and p.get("name") else ""))
    if p.get("about"):
        lines.append(f"What they make: {str(p['about'])[:200]}")
    if p.get("goal"):
        lines.append(f"What they want from their videos: {str(p['goal'])[:200]}")
    if p.get("vibes"):
        lines.append("The feeling they want: " + ", ".join(str(v) for v in p["vibes"][:6]))
    if p.get("pace"):
        lines.append(f"Their pace: {p['pace']}")
    if p.get("avoid"):
        lines.append(f"Never: {str(p['avoid'])[:200]}")
    out = ("CREATOR TASTE (their own words; let it shape what you keep and what you write):\n" + "\n".join(lines)) if lines else ""
    if rules:
        out = (out + "\n\n" if out else "") + rules
    return out


def time_of_day(when) -> str:
    """How a person says the hour: not a clock stamp."""
    if when is None:
        return ""
    h = when.hour
    return ("late night" if h < 5 else "early morning" if h < 8 else "morning" if h < 11 else "around noon" if h < 14
            else "afternoon" if h < 17 else "evening" if h < 20 else "night")


def stop_hour(picks: list) -> str:
    """The stop's time of day, only when all of it was filmed then, that day.
    A part can hold shots from different days (a short's parts are cut by
    count, select.sessions_of): her London-and-New-York upload had "night
    time" over a 3 am street, a noon museum and an 8 pm walk (bench
    2026-12-06). A stop that isn't one time says no hour."""
    whens = [p.shot.when for p in picks if getattr(p.shot, "when", None)]
    if not whens:
        return ""
    hours = {time_of_day(w) for w in whens}
    days = {w.date() for w in whens}
    return hours.pop() if len(hours) == 1 and len(days) == 1 else ""


def stop_places(plan: sel.Plan, found: dict | None) -> list[str | None]:
    """Each stop's place name, from its clips' GPS through Apple's geocoder
    (places.py); None where nothing was found. The venue itself ("Joe
    Coffee") when `found` carries the places around a shot and its picture
    agrees with one (places.venue_at) -- so the name appears without anyone
    typing it; else the neighbourhood, as before."""
    out: list[str | None] = []
    for picks in plan.sessions:
        place = None
        for p in picks:
            g = getattr(p.shot, "gps", None)
            if g and found:
                place = places.venue_at(g, getattr(p.shot, "labels", None), found)
                if place:
                    break
        for p in picks if not place else []:
            g = getattr(p.shot, "gps", None)
            if g and found:
                place = places.short_name(found.get(places.key(g)))
                if place:
                    break
        out.append(place)
    return out


# What a vlogger writes when the hour is all there is to say [prior]: the
# genre's words, not a clock and not a geotag.
HOUR_LINES = {"late night": "late night", "early morning": "early start", "morning": "good morning",
              "around noon": "midday", "afternoon": "afternoon", "evening": "evening", "night": "night time"}
PLACE_SEP = "\n"     # "Place\nline": the place rides above the line (the overlay's `sub`), as the describe captions do


def plain_lines(plan: sel.Plan, found: dict | None, memory=None, fmt: str | None = None,
                told: dict[str, str] | None = None) -> list[str]:
    """Without a key: one line per stop, the way a day vlog is captioned.
    A day spent on one campus said "Columbia University, morning",
    "…, around noon", "…, night" seven times over (2026-10-25): a geotag,
    not a caption. So the place is named once, above the line, where the
    day arrives there. The line is, first, one of the creator's own lines
    whose moment matches this one (captionmem.py: learnt from what she
    retyped, deleted and wrote by hand; no model writes a word); else what
    the picture shows (daylog's phrase table: "coffee run", "class time"),
    else how the day has moved on ("good morning", "night time") -- both
    shaped by her rules (her case, her ending, none of the lines she always
    deletes). No line is said twice, and a stop with nothing new to say
    says nothing (an empty line). `memory`: a captionmem.Memory (tests),
    else the one on this Mac. `told`: clip id -> the line the creator gave
    for that scene in this video's talk (director.py): it goes first, as
    typed -- nothing knows this moment better than what she just said
    about it."""
    from . import captionmem, daylog
    mem = memory if memory is not None else captionmem.Memory()
    named = stop_places(plan, found)
    out: list[str] = []
    said = {remix.TAG_TEXT.lower()}      # never the title again
    mem.used |= said
    last_hour = None
    for n_, (picks, arrived) in enumerate(zip(plan.sessions, arrivals(named))):
        if not picks:
            out.append("")
            continue
        if not mem.keep_place():
            arrived = None                # she takes the place line off every time
        hour = stop_hour(picks)
        labels: dict[str, float] = {}
        for p in picks[:4]:
            for k, v in (getattr(p.shot, "labels", None) or {}).items():
                labels[k] = max(labels.get(k, 0.0), float(v))
        ctx = captionmem.context(labels, picks[0].shot.when, named[n_], "stop", fmt)
        now = next((told[p.shot.clip_id] for p in picks if p.shot.clip_id in told), "") if told else ""
        hers = [now] if now and now.lower() not in said else mem.suggest(ctx)
        if hers:
            line = hers[0]
        else:
            line, hourly = "", False
            for p in picks:                # what the picture shows, most specific first, not said before
                line = next((x for x in daylog.phrases(getattr(p.shot, "labels", None) or {}) if x.lower() not in said), "")
                if line:
                    break
            if not line and hour and hour != last_hour and HOUR_LINES.get(hour, hour).lower() not in said:
                line, hourly = HOUR_LINES.get(hour, hour), True
            line = mem.shape(line, hour_line=hourly)
        if line:
            said.add(line.lower())
        out.append(f"{arrived}{PLACE_SEP}{line}" if arrived and line else (arrived or line))
        last_hour = hour or last_hour
    return out


def arrivals(named: list[str | None]) -> list[str | None]:
    """The place name only at the stop where the day arrives there."""
    out, last = [], None
    for place in named:
        out.append(place if place and place != last else None)
        last = place or last
    return out


def moments(clips: dict[str, dict], cut, fp: dict, judge=None, taste: str = "", bias: dict | None = None,
            fmt: str = "short", talking: set[str] | None = None, boost: dict | None = None,
            lift: float = 1.0) -> sel.Plan:
    if not is_vlog(fmt, fp):
        vlog.forget_motion()    # a short reads the index, as before (make.loosen)
        plan = remix.plan_shots(clips, fp, length=fp["duration"], cut=cut, judge=judge, taste=taste, bias=bias,
                                boost=boost, lift=lift)
    else:
        # the vlog grammar (vlog.py): shots with room to rest in, scenes of
        # wide -> medium -> close with talk broken up by cutaways, holds by
        # what each shot is (house.py). Holds can come out shorter than asked
        # (walks are cut short, some shots were filmed short), so a vlog that
        # lands well under its length asks for more moments once.
        # Holds follow movement read at frame rate (vlog.read_motion, cycle 25):
        # the clips are read here, once, rather than later for the taste pick.
        try:
            if inner.fine_enabled() and os.environ.get("VIBECUT_FINE_HOLD", "1") != "0":
                inner.warm_all(clips)
        except Exception as e:  # noqa: BLE001 -- the index's reading stands
            print(f"inner.warm: {e!r}", file=sys.stderr)
        length = fp["duration"]
        for _ in range(2):
            if beats.enabled():
                # the spine first (beats.py): chapters, their time and their peak, each a setup,
                # its steps and a payoff, the video ending on a sign-off -- then the grammar holds them.
                # What she told the Director (boost / lift) outranks it, as it does the old picker.
                plan = beats.plan(clips, cut, fp, talking, bias, length=length, boost=boost, lift=lift)
                vlog.flow(plan, clips, talking)
            else:
                plan = remix.plan_shots(clips, fp, length=length, cut=cut, judge=judge, taste=taste, bias=bias,
                                        min_s=vlog.MIN_PICK_S, boost=boost, lift=lift)
                vlog.scenes(plan, talking)
                vlog.flow(plan, clips, talking)
            vlog.breathe(plan, clips, fp, talking)
            if plan.duration >= vlog.LENGTH_OK * fp["duration"] or plan.duration <= 0:
                break
            length = min(fp["duration"] * fp["duration"] / plan.duration, fp["duration"] * vlog.ASK_MORE_MAX)
        if not plan.picks:
            # every clip filmed shorter than a vlog shot can rest (vlog.MIN_PICK_S): a phone of
            # Live Photos and quick grabs. Quick shots, not "add more footage" (cycle 28: 31
            # clips of 0.8 s made nothing at all).
            # The seats are counted for vlog-length holds (~2.5 s), so quick shots fill a
            # third of the length asked: ask again for as many more as the length needs
            # (cycle 29: 31 clips of 0.8 s gave 10 shots, 9 s of the 28 promised). The
            # clips themselves still bound it: one moment a clip.
            length = fp["duration"]
            for _ in range(3):
                if beats.enabled():
                    plan = beats.plan(clips, cut, fp, talking, bias, length=length, boost=boost, lift=lift,
                                      min_s=sel.MIN_SHOT_S)
                    vlog.flow(plan, clips, talking)
                else:
                    plan = remix.plan_shots(clips, fp, length=length, cut=cut, judge=judge, taste=taste,
                                            bias=bias, min_s=sel.MIN_SHOT_S, boost=boost, lift=lift)
                    vlog.scenes(plan, talking)
                    vlog.flow(plan, clips, talking)
                vlog.breathe(plan, clips, fp, talking)
                if plan.duration >= vlog.LENGTH_OK * fp["duration"] or plan.duration <= 0:
                    break
                length *= min(QUICK_ASK_MAX, fp["duration"] / plan.duration)
            if plan.picks:
                plan.notes.append("every clip was filmed short, so the shots are quick")
        plan.notes.append(vlog.describe(plan))
    # The hook is lifted out of its stop, not copied: a Remix played the hook
    # shot again in its place (sarah: never the same shot twice). A stop that
    # was only its hook is not lost: it opens the video.
    hooked = {p.shot.id for p in plan.hook}
    for sess in plan.sessions:
        sess[:] = [p for p in sess if p.shot.id not in hooked]
    if is_vlog(fmt, fp) and plan.duration < fp["duration"]:
        # no more moments to ask for: the ones it has hold longer, so the length promised is the length made
        vlog.fill(plan, clips, fp["duration"], talking)
    if is_vlog(fmt, fp):
        vlog.leave_tails(plan, clips, talking)
        n = vlog.jump_cuts(plan, clips, talking) + vlog.jump_runs(plan, clips, talking)
        if n:
            plan.notes.append(f"{n} long steady clip{'s' if n > 1 else ''} told in two pieces, the slow middle left out")
    return plan


QUICK_ASK_MAX = 4.0      # a shoot of only short clips may ask for up to this many times the seats a round (cycle 29)


END_BEATS = 2            # the last shot holds at least this many beats, so the end lands [prior]


def end_strong(plan: sel.Plan) -> bool:
    """A short lands on something: the last stop's strongest moment goes
    last. The hook is deliberate; before this the ending was whatever came
    last in the day (eval 2026-10-11: a day that winds down ended on its
    quietest footage). Only the last stop is reordered, and only if its
    strongest isn't already last. Returns whether anything moved."""
    if not plan.sessions or not plan.sessions[-1]:
        return False
    last = plan.sessions[-1]
    best = max(last, key=lambda p: p.score)
    if last[-1] is best:
        return False
    last.remove(best)
    last.append(best)
    best.why = (best.why + "; ends the video").strip("; ")
    return True


def end_beats(fp: dict, period: float) -> int:
    """How many beats the ending holds: the references' last shot in beats
    (1–4), else END_BEATS."""
    last = fp.get("last_s")
    if last:
        return int(min(4, max(1, round(float(last) / period))))
    return END_BEATS


def hold_ending(clips: dict[str, dict], plan: sel.Plan, period: float, beats: int = END_BEATS) -> None:
    """The last shot gets `beats` beats if it was filmed long enough."""
    if not plan.sessions or not plan.sessions[-1]:
        return
    p = plan.sessions[-1][-1]
    want = beats * period
    if p.duration + 1e-3 < want:
        p.start, p.end, p.short = sel.window(clips, p.shot, want)


def pace_of(fp: dict) -> str:
    """The cut's own tempo word, from the shots it was made of."""
    med = float(fp.get("median_s") or 2.0)
    return "fast" if med < 1.3 else "calm" if med > 3.0 else "balanced"


def fit_beat(plan: sel.Plan, clips: dict[str, dict], fp: dict, fmt: str, period: float,
             talking: set[str] | None = None) -> None:
    """The plan onto the track: a reel's cuts every one on the grid; a vlog's
    scene changes on its phrases and the cuts inside where the action ends
    (the good vlogs cut on a sound a third of the time, house.py)."""
    if is_vlog(fmt, fp):
        vlog.phrase(plan, clips, period, fp, talking)
    elif fp.get("refs_used") or os.environ.get("VIBECUT_LOOSE", "1") == "0":
        remix.quantise(plan, clips, period)      # a copied reel keeps its every-cut-on-the-grid
    else:
        loosen(plan, clips, period)


# A short of her own (no reel copied): the hook ends on a whole beat (the
# drop), each scene as a whole lasts whole beats so the scene changes hit
# the beat, and the shots inside take lengths by what they show -- still
# ones longer, busy ones shorter. Before 2026-12-07 every shot was a whole
# number of half-beats: the file critic read 100% of lengths on the grid
# against the pro shorts' 20% (the taste model's weight on it is -0.59),
# "a metronome cut". [MIN_S prior]
LOOSE_MIN_S = 0.5


def loosen(plan: sel.Plan, clips: dict[str, dict], period: float) -> None:
    for p in plan.hook:
        beats = max(2, int(round(p.duration / period)))
        p.start, p.end, p.short = sel.window(clips, p.shot, beats * period)
    # the beat is counted from the drop at the hook's end (the song is placed so),
    # not from 0: a hook filmed shorter than its beats moved every scene change
    # off the grid by the difference (bench 2026-12-07: 44 ms)
    t = 0.0
    for sess in plan.sessions:
        if not sess:
            continue
        wants = [max(LOOSE_MIN_S, p.duration * vlog.stillness(p.shot)) for p in sess]
        # the scene ends on the beat nearest where it would end, measured from where it
        # really starts, so millisecond roundings never add up across scenes
        end = max(round((t + sum(wants)) / period), math.floor(t / period + 1e-6) + 1) * period
        total = end - t
        k = total / sum(wants)
        for p, w in zip(sess, wants):
            p.start, p.end, p.short = sel.window(clips, p.shot, max(LOOSE_MIN_S, w * k))
        _settle(sess, clips, total, period, t)
        t += sum(p.duration for p in sess)


def _settle(sess: list[sel.Pick], clips: dict[str, dict], total: float, period: float, t0: float = 0.0) -> None:
    """Make the scene `total` seconds long: the slack goes to the shots with
    filmed seconds to spare (the longest-filmed first); if the footage
    can't give it, the scene is the whole beats it can fill."""
    slack = total - sum(p.duration for p in sess)
    if slack > 1e-3:
        for p in sorted(sess, key=lambda q: -(q.shot.end - q.shot.start - q.duration)):
            room = (p.shot.end - p.shot.start) - p.duration
            if room <= 1e-3:
                continue
            add = min(room, slack)
            p.start, p.end, p.short = sel.window(clips, p.shot, p.duration + add)
            slack = total - sum(q.duration for q in sess)
            if slack <= 1e-3:
                break
        if slack > 1e-3:
            have = t0 + sum(p.duration for p in sess)
            total = max(math.floor(t0 / period + 1e-6) + 1, math.floor(have / period + 1e-6)) * period - t0
            slack = total - sum(p.duration for p in sess)
    # too long (or rounded down): shave the longest, never under the floor
    while slack < -1e-3:
        p = max(sess, key=lambda q: q.duration)
        cut = min(-slack, p.duration - LOOSE_MIN_S)
        if cut <= 1e-3:
            break
        p.end = round(p.end - cut, 3)
        slack += cut
    # the last shot takes the millisecond left by rounding, so the cut is on the beat
    last = sess[-1]
    fix = total - sum(p.duration for p in sess)
    if abs(fix) < 0.01 and last.duration + fix >= LOOSE_MIN_S and (fix < 0 or last.end + fix <= last.shot.end):
        last.end = round(last.end + fix, 4)


def music(clips: dict[str, dict], plan: sel.Plan, fp: dict, pace: str, own: list[mu.Track] | None,
          progress=None, pool: list[mu.Track] | None = None, fmt: str = "short",
          talking: set[str] | None = None, look: str | None = None) -> tuple[dict | None, str]:
    """A track for this plan, and the plan re-cut to its beat. `pool` stands
    in for bed.candidates in tests. Returns (pick, where it came from)."""
    source = "given"
    if pool is None:
        pool, source = bed.candidates(pace, own, progress)
    hook_s = opening_s(plan, fp)
    # the top few, best first (songs.py): the first goes under the video, the
    # rest are the Music panel's swaps; the look and the creator's past picks lean it
    from . import songs
    lean, footage = song_lean(plan, clips, fmt, pool, look)
    ranked = remix.rank_from(pool, fp, plan.duration + 4.0, hook_s, songs.N, lean)
    if not ranked and source not in ("given", bed.PACK):
        # nothing the search found fits (2026-12-06 audit: the Make came out
        # silent here while bed.start already fell back): VibeCut's own songs
        pool, source = bed.fallback(pace, progress), bed.PACK
        lean, footage = song_lean(plan, clips, fmt, pool, look)
        ranked = remix.rank_from(pool, fp, plan.duration + 4.0, hook_s, songs.N, lean)
    for r in ranked:
        r["footage"] = footage     # what the creator's own swaps teach is read against this (musicfit.learn_pick)
    mx = ranked[0] if ranked else None
    if mx:
        mx["others"] = ranked[1:]
        fit_beat(plan, clips, fp, fmt, mx["period"], talking)
        hold_ending(clips, plan, mx["period"], end_beats(fp, mx["period"]))
        hook_s = opening_s(plan, fp)
        start = mx["drop"] - hook_s
        if start < 0:
            # the opening runs longer than the song's lead-in to its drop: a later
            # bar line, so the grid stays where the cuts were fitted (clamped to 0,
            # every cut sat off the beat by the remainder; 2026-12-06 benchmark)
            bar = 4 * mx["period"]
            start += math.ceil(-start / bar - 1e-9) * bar
            mx["drop"] = round(start + hook_s, 3)
        mx["in"] = round(max(0.0, start), 3)
    return mx, source


def song_lean(plan: sel.Plan, clips: dict[str, dict], fmt: str, pool: list[mu.Track], look: str | None):
    """The lean every candidate song gets: the look and the creator's past
    picks (songs.lean_for), plus, for this footage, the pros' song chooser
    once it is trusted and the creator's own swaps once there are a few
    (taste.musicfit). -> (lean, the footage numbers it read)."""
    from . import songs
    base = songs.lean_for(look)
    footage = None
    fit = None
    if os.environ.get("VIBECUT_MUSICFIT", "1") != "0":
        try:
            from taste import musicfit
            footage = musicfit.footage_of(plan, clips, short=fmt == "short")
            fit = musicfit.lean(footage, pool)
        except Exception:  # noqa: BLE001 -- the chooser is an opinion, never a reason to fail a Make
            fit = None
    if fit is None:
        return base, footage
    return (lambda t: base(t) + fit(t)), footage


def words(plan: sel.Plan, about: str, taste: str = "", ask=None, fp: dict | None = None,
          found: dict | None = None, phrasing: list[str] | None = None,
          told: dict[str, str] | None = None) -> list[str] | None:
    """One line per stop. With a key: Claude, with the creator's taste, from
    each stop's place, time and labels -- the writer the describe captions
    use (llm.day_phrases), lent the creator's own lines (`phrasing`) and the
    reel's. Without one (or when it fails): place and time of day, plainly
    (plain_lines). `ask(items, about, taste)` stands in for tests."""
    plain = plain_lines(plan, found, told=told)
    named = stop_places(plan, found)
    if ask is None:
        from . import llm
        if not llm.available():
            return plain
        ask = llm.day_phrases
    items = []
    for n_, picks in enumerate(plan.sessions):
        if not picks:
            items.append({"time": "", "labels": []})
            continue
        labels: dict[str, float] = {}
        for p in picks[:4]:
            for k, v in (getattr(p.shot, "labels", None) or {}).items():
                labels[k] = max(labels.get(k, 0.0), float(v))
        top = [k for k, _ in sorted(labels.items(), key=lambda kv: -kv[1])[:6]]
        where = named[n_] or ""
        items.append({"time": remix._clock(picks[0].shot.when) if picks[0].shot.when else "",
                      "labels": ([f"at {where}"] if where else []) + top})
    if phrasing:
        taste = (taste + "\n\n" if taste else "") + "LINES THE CREATOR WROTE THEMSELVES (their voice; match it): " + "; ".join(phrasing[:8])
    samples = ((fp or {}).get("text") or {}).get("samples") or []
    if samples:
        # the reel's own lines, so the writer hears how they phrase things -- never copied
        taste = (taste + "\n\n" if taste else "") + "LINES FROM THE REFERENCE REEL (their way of saying it; write new ones in that spirit, never these): " + "; ".join(samples[:8])
    try:
        lines = ask(items, about, taste)
    except Exception:  # noqa: BLE001 -- place and time stand
        return plain
    got = [str(x).strip() for x in lines][:len(items)] + [""] * max(0, len(items) - len(lines))
    # the writer's line, with the place above it where the day arrives there, as without one
    arrived = arrivals(named)
    # a line she gave for a scene in this video's talk stands; the writer fills the rest
    hers = [bool(told) and any(p.shot.clip_id in told for p in picks) for picks in plan.sessions]
    return [plain[i] if hers[i] else (f"{arrived[i]}{PLACE_SEP}{g}" if arrived[i] and g else g) or plain[i]
            for i, g in enumerate(got)]


# A teaser (2026-10-26, the side-by-side against two travel vlogs: both open
# on a reason to keep watching -- Seoul on a "preview" of later moments,
# Tokyo on why she went -- while ours opened on "A day in my life" over the
# first shot). Rule-based: one glimpse from each of up to TEASE_N later
# stops, its strongest moment that isn't someone talking (a word cut short
# reads as a mistake), in the day's order, before the hook; the title and
# the music's drop come in after it. A glimpse uses seconds of its shot
# outside the ones the body shows where the shot was filmed long enough,
# else the middle of them (a preview shows what's coming). [priors]
TEASE_N = 5          # glimpses at most
TEASE_MIN = 3        # fewer later stops than this: no teaser (two glimpses aren't a preview)
TEASE_S = 1.0        # a glimpse's length before the beat fit (about two beats)
TEASE_ROOM_S = 0.6   # the least a side of the shot must have spare to give a glimpse its own seconds


def teaser(plan: sel.Plan, fmt: str, fp: dict, talking: set[str] | None = None) -> int:
    """Put a teaser on a vlog's plan (`plan.teaser`); returns how many
    glimpses. A short already opens on its hook and the drop; a copied reel
    opens the way the reel does."""
    plan.teaser = []
    if not is_vlog(fmt, fp) or not plan.hook or os.environ.get("VIBECUT_TEASER", "1") == "0":
        return 0
    talking = talking or set()
    later = []
    for si, sess in enumerate(plan.sessions):
        if si == 0:
            continue                       # the first stop plays straight after the title
        quiet = [p for p in sess if p.shot.id not in talking]
        if quiet:
            later.append((si, max(quiet, key=lambda p: (float(getattr(p.shot, "worth", None) or 0.0), p.score))))
    if len(later) < TEASE_MIN:
        return 0
    if len(later) > TEASE_N:               # spread across the day, not its first hours
        step = (len(later) - 1) / (TEASE_N - 1)
        later = [later[round(i * step)] for i in range(TEASE_N)]
    for si, p in later:
        lo, hi = float(p.shot.start), float(p.shot.end)
        before, after = p.start - lo, hi - p.end
        if max(before, after) >= TEASE_ROOM_S:
            room = (lo, p.start) if before >= after else (p.end, hi)
        else:
            room = (p.start, p.end)
        mid = (room[0] + room[1]) / 2
        a = max(room[0], min(mid - TEASE_S / 2, room[1] - TEASE_S))
        plan.teaser.append(sel.Pick(p.shot, "teaser", round(a, 3), round(min(room[1], a + TEASE_S), 3), p.score,
                                    "a glimpse of what's coming", si, room=room))
    plan.notes.append(f"Opens on {len(plan.teaser)} glimpses of what's coming, then the title.")
    return len(plan.teaser)


def opening_s(plan: sel.Plan, fp: dict | None = None) -> float:
    """Where the opening ends -- the music's drop goes there: after a
    teaser, else after the hook."""
    if plan.teaser:
        return sum(p.duration for p in plan.teaser)
    return sum(p.duration for p in plan.hook) or float((fp or {}).get("hook_s") or 0.0)


FILL_BARS = 0.08   # a shot that would leave more of the frame than this as bars fills it [prior]


def bars_share(w: float, h: float, W: float, H: float) -> float:
    """How much of a W x H frame a w x h picture fitted whole leaves empty.
    The rule used to be "filmed the other way up"; a 4:3 Live Photo in a 9:16
    short is the same way up and still left a quarter of the frame black
    (bench 2026-12-06, her London clips)."""
    a, A = w / h, W / H
    return 1.0 - min(a / A, A / a)


def fill_ops(plan: sel.Plan, clips: dict[str, dict] | None, fmt: str) -> list[dict]:
    """Shots filmed the other way to the frame fill it, the crop kept on the
    people in them (aim.py), as `set_shot {fill, aim}` -- board state, so the
    preview draws the crop the export renders. The side-by-side of 2026-10-26:
    a wide Make of her 41 vertical clips showed every shot as a strip between
    black bars, two thirds of the picture empty, against two filled 16:9
    vlogs; the crop that follows people already existed, but only for the
    one-click other-frame version. A shot with no face is aimed at someone
    seen from behind, else at its detail (aim.place); only a shot with
    nothing to choose between keeps the middle (no `aim`)."""
    if not clips:
        return []
    from . import aim as am, export
    size = export.frame_size([], clips, fmt)
    W, H = size["w"], size["h"]
    tall = H > W
    todo = []
    for p in plan.picks:
        c = clips.get(p.shot.clip_id)
        if not c:
            continue
        w, h = c.get("width") or 0, c.get("height") or 0
        if not (w and h):
            try:
                d = export._display(c["path"])
                w, h = d["w"], d["h"]
            except Exception:  # noqa: BLE001 -- a size we can't read is left as it is
                continue
        if (h > w) != tall or bars_share(w, h, W, H) > FILL_BARS:
            todo.append((p, c, w, h))
    if not todo:
        return []
    found = am.boxes(list({c["id"]: c for _, c, _, _ in todo}.values()))
    people = am.bodies(list({c["id"]: c for _, c, _, _ in todo}.values()))
    keys = {id(p): remix.teaser_key(p, i) for i, p in enumerate(plan.teaser)}   # a teaser glimpse has its own entry
    out, seen = [], set()
    for p, c, w, h in todo:
        k_ = keys.get(id(p), p.shot.id)
        if k_ in seen:
            continue
        seen.add(k_)
        k = max(W / w, H / h)
        faces = found.get(c["id"])
        win = (W / (k * w), H / (k * h))
        it = {"src_start": p.start, "src_end": p.end}
        at = am.place(it, c, faces, people.get(c["id"]), win)
        if am.cuts_face(it, c, faces, win, at):
            # filling would cut a head off (a close selfie is taller than the window): the whole
            # picture instead, over a blur of itself -- no bars, no one cut
            out.append({"op": "set_shot", "shot": k_, "backdrop": "blur"})
            continue
        op = {"op": "set_shot", "shot": k_, "fill": True}
        if at:
            op["aim"] = list(at)
        out.append(op)
    return out


def ops(plan: sel.Plan, fp: dict, mx: dict | None, fmt: str, look: str | None, about: str,
        talking: set[str], name: str = "Your video", lines: list[str] | None = None,
        chapters: list[dict] | None = None, clips: dict[str, dict] | None = None) -> list[dict]:
    """Everything the turn applies: the board, the bed, the look, the words.
    `chapters` (story.py): the plan's chapters, which then carry the words --
    a designed title and a plain line under it each -- instead of a clock
    time per stop."""
    plain = bool(fp.get("plain"))     # a style that asks for plain cuts (dna.py): nothing below moves the picture
    ramp = None if plain else ramp_hook(plan, mx, fmt)
    board = remix.board_of(plan, fp, name)
    board["option"] = "made"
    board["structure"] = (f"Made from your clips, cut like {fp['like']} — " if fp.get("like")
                          else "Made from your clips in the style of your references — " if fp.get("refs_used")
                          else "Made from your clips — ") + remix.describe(fp)
    if chapters:
        board["structure"] = f"Told in {len(chapters)} chapters, each a setup, its steps and a payoff — " + remix.describe(fp)
    out: list[dict] = [{"op": "choose_option", "option": "made", "snapshot": board}]
    # before the hook's split, so both halves of it keep the crop
    out.extend(fill_ops(plan, clips, fmt))
    if mx:
        lv = LEVELS.get(fmt, LEVELS["tall"])
        m = {"op": "set_music", "track": mx["track"].id, "in": mx["in"], "gain": lv["gain"], "original": lv["original"],
             "level": True, "fade_out": min(3.0, max(1.5, 4 * mx["period"])), "duck": [], "sfx": []}
        if remix.grid_of(mx):
            m["grid"] = remix.grid_of(mx)
        if fmt != "short" and talking:
            m["duck"] = bed.ducks(board, talking)
        if is_vlog(fmt, fp):
            # the place's own sound up front, music rising at a scene change and
            # stepping out while someone talks to the lens (house.py)
            m["gain"] = vlog.MUSIC_GAIN
            m["duck"] = vlog.talk_out(board, talking) + vlog.swells(plan)
        out.append(m)
    if is_vlog(fmt, fp):
        out.extend(vlog.carries(plan))                       # the place's sound runs on under the next shot
        if os.environ.get("VIBECUT_PLACE", "1") != "0":
            out.extend(vlog.place_levels(board, clips or {}, talking))   # loud places turned down to the rest
    if look:
        out.append({"op": "set_look", "look": look})
    if not plain:
        out.extend(punches(plan, mx, not is_vlog(fmt, fp)))
    if ramp:
        hook_key, cut_at, second = ramp
        out.append({"op": "split", "shot": hook_key, "at": cut_at})
        out.append({"op": "set_shot", "shot": second, "speed": RAMP_SPEED})
        if look in FLASH_LOOKS:
            out.append({"op": "set_transition", "shot": second, "kind": "flash", "dur": FLASH_S})
    elif look in FLASH_LOOKS and plan.hook and mx and not is_vlog(fmt, fp) and not plain:
        out.append({"op": "set_transition", "shot": plan.hook[-1].shot.id, "kind": "flash", "dur": FLASH_S})
    if chapters:
        return out + story.heading_ops(plan, chapters)    # beat-anchored, so the ramp moves nothing
    # the references' words: where they sit, how long they hold, whether a
    # reel that opens on its footage gets a title at all, caps or not
    text = fp.get("text")
    with_title, hold = True, None
    if text:
        if text["share"] < 0.05:
            return out                      # a wordless reel makes a wordless video
        style_op: dict = {"op": "overlay_style", "source": "reference"}
        if text.get("band") in ("bottom", "middle"):
            style_op["captions"] = "center" if text["band"] == "middle" else "bottom"   # the two places captions go
        if text.get("upper"):
            style_op["template"] = "bold"
        if len(style_op) > 2:
            out.append(style_op)
        hold = text.get("hold_s")
        with_title = text.get("first_s") is None or text["first_s"] <= fp.get("hook_s", 1.5) + 0.5
    title = (about or "").split(",")[0].strip()[:40] or None
    if lines is None:
        lines = plain_lines(plan, None)      # called without a writer: at least the time of day
    if lines and text and text.get("upper"):
        lines = [l.upper() for l in lines]
    for c in remix.captions(plan, title, None, hold_s=hold, with_title=with_title, phrases=lines, clock=False):
        if c["kind"] == "title":
            out.append({"op": "add_overlay", "kind": "title", "text": c["text"], "sub": c.get("sub", ""),
                        "anchor": {"to": "edit"}, "at": round(c["start"], 2), "dur": round(c["end"] - c["start"], 2), "anim": "rise"})
        elif c["kind"] == "scene" and not fp.get("titles_only"):     # a style of few words (dna.py): the title alone
            # a vlog's words sit low, as in the good vlogs (12% of their words' time at the top, house.py)
            sub, _, text = c["text"].rpartition(PLACE_SEP)
            op_ = {"op": "add_overlay", "kind": "part", "text": text or sub, "pos": "bottom-left" if is_vlog(fmt, fp) else "top",
                   "size": "S", "start": c["start"], "dur": round(c["end"] - c["start"], 2), "anim": "rise"}
            if sub and text:
                op_["sub"] = sub                 # the place, named once, above the line
            out.append(op_)
    return out


# Motion on the beat [priors]: the hook pushes in, the first shot after the
# drop hits (a harder push), every bar's first shot pushes a little,
# alternating in and out so nothing sits still. The reels the creator
# brought are built on this; before 2026-10-18 only text moved.
PUSH_HOOK, PUSH_HIT, PUSH_BAR = 0.08, 0.14, 0.05
BAR_BEATS = 4


def punches(plan: sel.Plan, mx: dict | None, on_beat: bool = True) -> list[dict]:
    """set_shot ops with a push per shot: the hook, the hit on the drop, the
    bars. With no beat known, only the hook and the first body shot move."""
    out: list[dict] = []
    seen: set[str] = set()

    def push(pick: sel.Pick, z: float) -> None:
        k = pick.shot.id
        if k in seen:
            return
        seen.add(k)
        out.append({"op": "set_shot", "shot": k, "punch": round(z, 3)})

    for h in plan.hook:
        push(h, PUSH_HOOK)
    body = [p for sess in plan.sessions for p in sess]
    if not body or not on_beat:
        return out                 # a vlog rests: only the hook pushes
    push(body[0], PUSH_HIT)
    if mx:
        period, sign = mx["period"], 1
        t = body[0].duration
        for p in body[1:]:
            beat = t / period
            if abs(beat - round(beat / BAR_BEATS) * BAR_BEATS) < 0.26:   # this shot starts a bar
                push(p, sign * PUSH_BAR)
                sign = -sign
            t += p.duration
    return out


# Into the drop [priors]: the hook's last beat runs at RAMP_SPEED (two beats
# of footage in one), and for the loud looks a white flash sits on the cut.
# Both are the ops a person could do by hand (split, speed, a transition),
# so they show in History and undo like anything else.
RAMP_SPEED = 2.0
FLASH_LOOKS = ("hype", "playful")

FLASH_S = 0.2


def ramp_hook(plan: sel.Plan, mx: dict | None, fmt: str) -> tuple[str, float, str] | None:
    """Extend the hook by one beat of footage so its last beat can run at
    RAMP_SPEED without moving the drop. Returns (hook key, split at, second
    piece's key) or None when there's no beat, no hook, or no footage past it."""
    if not mx or not plan.hook or fmt != "short":
        return None
    p = plan.hook[-1]
    period = mx["period"]
    if p.duration < 2 * period - 1e-3 or p.end + period > p.shot.end + 1e-3:
        return None
    cut_at = round(p.end - period, 3)         # the last sequence beat starts here…
    p.end = round(p.end + period, 3)          # …and shows two beats of footage, at 2×
    return p.shot.id, cut_at, f"{p.shot.id}~{int(round(cut_at * 1000))}"


def say(plan: sel.Plan, fp: dict, mx: dict | None, source: str, judged: bool, ai: dict | None = None,
        fmt: str = "short") -> str:
    like = fp.get("like")         # a saved recipe names itself (recipes.py)
    parts = [f"Made your video: {len(plan.picks)} moments, {plan.duration:.0f} s"
             + (f", cut like {like}" if like else ", in the style of your references" if fp.get("refs_used") else "") + "."]
    if ai and ai.get("chapters"):
        parts.append(f"{ai['model']} planned it as {ai['chapters']} chapters (cost ${ai['cost']:.3f}).")
    elif ai and ai.get("error"):
        parts.append(f"The story plan didn't work ({ai['error']}), so the usual rules picked the moments."
                     + (f" That try cost ${ai['cost']:.3f}." if ai.get("cost") else ""))
    if not (ai and ai.get("chapters")) and beats.say(plan):
        parts.append(beats.say(plan))
    t = fp.get("text")
    if fp.get("refs_used") and t:
        src = "like your recipe" if like else "like the reel"
        parts.append(f"No words, {src}." if t["share"] < 0.05 else
                     f"Words at the {t.get('band') or 'bottom'}, held about {t.get('hold_s') or 1.5:.1f} s, {src}.")
    if mx and is_vlog(fmt, fp):
        # a vlog has no ramp and no push on the bar (vlog.py): its scenes change on the phrases
        parts.append(f"Music: {mx['track'].title} ({mx['bpm']:.0f} BPM, from {source}); each chapter changes on "
                     "its phrases, under the place's own sound.")
    elif mx:
        beat_says = ("every cut sits on its beat" if fp.get("refs_used") or os.environ.get("VIBECUT_LOOSE", "1") == "0"
                     else "every scene changes on its beat and the shots inside follow what they show")
        parts.append(f"Music: {mx['track'].title} ({mx['bpm']:.0f} BPM, from {source}); {beat_says}, "
                     "the hook speeds into the drop, the picture pushes in on it and on every bar.")
    if mx and mx.get("looped"):
        parts.append("The song is shorter than the video, so a stretch of it repeats, cut on its bar lines.")
    if not mx and source.startswith("off"):
        parts.append("No music, as you had it last time; Music in the rail puts one under it.")
    elif not mx:
        parts.append("No track fit, so it plays with its own sound; Music in the rail finds one.")
    if judged:
        parts.append("Claude judged the moments from one frame each.")
    parts.append("Undo takes all of it back.")
    return " ".join(parts)


# --------------------------------------------------------------------------
# the job
# --------------------------------------------------------------------------

class Job:
    def __init__(self) -> None:
        self.id = uuid.uuid4().hex[:10]
        self.stage = "queued"
        self.line = ""
        self.done, self.total = 0, 0
        self.error: str | None = None
        self.started = time.time()
        self.result: dict | None = None
        # on_done has put the turn on the edit (or there was nothing to put). Until then nobody is
        # told "done": the app reads the edit the moment it hears it, and must find the new video
        # there, not the one before (2026-11-30: the job said done a moment before its turn landed).
        self.landed = False

    def public(self) -> dict:
        stage = self.stage if self.stage != "done" or self.landed else "landing"
        return {"id": self.id, "stage": stage, "line": (self.line if stage == self.stage else "") or STAGES.get(stage, ""),
                "done": self.done, "total": self.total, "error": self.error,
                "elapsed": round(time.time() - self.started, 1)}


JOBS: dict[str, Job] = {}


def start(clips: dict[str, dict], cut, fmt: str, pace: str, look: str | None, about: str, seconds: float,
          own: list[mu.Track] | None, styles: list[dict] | None, judge, on_done, want_music: bool = True,
          register=None, vibe: dict | None = None, taste: str = "", words_ask=None,
          bias: dict | None = None, found: dict | None = None, phrasing: list[str] | None = None,
          use_ai: bool = False, check=None, want_sfx: bool = True, told: dict | None = None,
          shape: dict | None = None) -> Job:
    """Run the pipeline in a thread; `on_done(job)` puts the ops on the session.
    Everything the thread needs is copied in now, so later edits can't move it.
    `register(job)` is called before the thread starts: a fast job (no music,
    few clips) can finish before the caller has even seen it. `check(ops,
    beat period, editor pass ops) -> dict`: the AI looks at the finished cut (selfcheck.py),
    only when this edit's AI cost was agreed; its fixes land as a turn of
    their own, so they undo on their own. `told`: what the creator said in
    this video's talk, as director.effects gives it -- the highlight's
    boost, the clips to leave out, her lines, a quiet ending, and her words
    for the story planner. The talk outranks the measurements. `shape`: the
    creator's own style (dna.py) laid over the fingerprint, group by group --
    the pace from one source, the words from another; `plain` in it means no
    motion is added (no ramp, push, flash or transition sound). `told`'s
    `order` "time": she asked for the order it was filmed (chrono.py) -- no
    teaser, no hook lifted out of its stop, no strongest-last, and no taste
    model trying other orders."""
    told = told or {}
    in_order = told.get("order") == "time"
    if told.get("skip"):
        # left out for this video only: the clips stay in Media, to be moved back in
        cut = (set(cut[0]) | set(told["skip"]), cut[1]) if cut else (set(told["skip"]), {})
    if told.get("bias"):
        bias = {**(bias or {}), **{k: max(v, (bias or {}).get(k, 0.0)) for k, v in told["bias"].items()}}
    if told.get("context"):
        taste = (taste + "\n\n" if taste else "") + told["context"]
    lines_told = told.get("lines") or None
    job = Job()
    JOBS[job.id] = job
    if register:
        register(job)

    def progress(done: int, total: int) -> None:
        job.done, job.total = done, total

    def run() -> None:
        try:
            job.stage = "choosing"
            fp = fingerprint(fmt, pace, seconds, styles, vibe)
            if shape:
                fp = {**fp, **shape}
            plan, chapters, ai = None, None, None
            if use_ai and oai.enabled() and not styles and not vibe and not fp.get("refs_used"):
                # the story editor (story.py): only with the AI switch on and this edit's cost agreed;
                # references or a chosen vibe set the cut themselves
                job.line = "Planning the story…"
                try:
                    plan, chapters, _title, usage = story.plan(clips, cut, fmt, fp["duration"], about,
                                                               taste=taste, phrasing=phrasing)
                    ai = {"model": usage.get("model"), "cost": usage.get("cost", 0.0), "chapters": len(chapters),
                          "tokens_in": usage.get("prompt_tokens"), "tokens_out": usage.get("completion_tokens")}
                except Exception as e:  # noqa: BLE001 -- the rules make the edit instead, and say so
                    paid = (getattr(e, "usage", None) or {}).get("cost", 0.0)
                    plan, chapters, ai = None, None, {"error": str(e)[:160], "cost": paid}
                job.line = ""
            pool, _ = sb.usable(sb.shots_from_clips(list(clips.values()), cut))
            talking = tempo.talking(list(clips.values()), pool)
            if plan is None:
                plan = moments(clips, cut, fp, judge, taste, bias, fmt, talking, told.get("boost"),
                               told.get("lift", 1.0))
                if not in_order:
                    teaser(plan, fmt, fp, talking)   # a vlog opens on glimpses of what's coming (AI chapters plan their own)
            if not plan.picks:
                raise ValueError("none of the clips had a moment worth keeping — add more footage")
            if in_order:
                chrono.plan(plan, chapters)   # her word on the whole video outranks the grammar's order
            elif not chapters and not is_vlog(fmt, fp):
                end_strong(plan)      # the AI ends each chapter on its payoff, a vlog's scene on its detail or face
            # the taste model weighs a few cuts of these moments (tastepick.py), on the
            # rules path only: AI chapters name their own picks. It needs the plan as
            # it is before the music re-cuts it to the beat.
            raw = None
            if not chapters:
                try:
                    from . import tastepick
                    # not when she named the highlight or the ending: a version that opens or
                    # ends somewhere else would undo what she said
                    raw = (tastepick.copy_plan(plan) if tastepick.enabled(fmt)
                           and not (told.get("boost") or told.get("quiet_end") or in_order) else None)
                except Exception as e:  # noqa: BLE001 -- no model to ask: today's edit, as before
                    print(f"tastepick: {e!r}; today's edit stands", file=sys.stderr)
            job.stage = "music"
            remake = {"raw": _copy_plan(plan), "fp": fp, "fmt": fmt, "look": look, "about": about, "talking": talking}
            mx, source = (music(clips, plan, fp, pace, own, progress, fmt=fmt, talking=talking, look=look) if want_music
                          else (None, "off, as last time"))
            if told.get("quiet_end"):
                # a quiet ending rests on its last shot, as long as it was filmed, music or not
                from . import director
                period = mx["period"] if mx else 1.0
                hold_ending(clips, plan, period, max(1, round(director.QUIET_END_S / period)))
            job.stage = "words"
            judged = any(n.startswith("Claude judged") for n in plan.notes)
            # chapters carry their own words (a designed title over a line), else a line per stop
            lines = None if chapters else words(plan, about, taste, words_ask, fp, found, phrasing, lines_told)
            if lines and told.get("quiet_end"):
                lines[-1] = ""            # a quiet ending has no words over it
            # only a writer's lines are "written": place and time of day are the plain fallback
            plain_now = plain_lines(plan, found, told=lines_told)
            if plain_now and told.get("quiet_end"):
                plain_now[-1] = ""
            wrote = bool(lines) and lines != plain_now
            made = ops(plan, fp, mx, fmt, look, about, talking, lines=lines, chapters=chapters, clips=clips)
            picked = deck = None
            if raw is not None or agent_on():
                # the taste model reads the plan as a viewer sees the file: each clip's
                # frame-rate motion and its own cuts, read once and kept (cycle 18)
                try:
                    from . import inner
                    if inner.fine_enabled():
                        job.line = "Watching the clips closely…"
                        inner.warm_all(clips)
                except Exception as e:  # noqa: BLE001 -- the index's reading stands
                    print(f"inner.warm: {e!r}", file=sys.stderr)
            if raw is not None:
                job.line = "Weighing a few cuts…"
                base = (plan, mx, made)
                try:
                    plan, mx, made, picked = tastepick.choose(clips, raw, fp, mx, fmt, look, about, talking, lines, base)
                    # what the "which do you like better?" cards cut their versions from (prefer.py)
                    deck = {"raw": raw, "base": base, "clips": clips, "fp": fp, "mx": base[1], "fmt": fmt,
                            "look": look, "about": about, "talking": talking, "lines": lines, "sfx": want_sfx}
                except Exception as e:  # noqa: BLE001 -- today's edit stands; the video is always made
                    print(f"tastepick: {e!r}; today's edit stands", file=sys.stderr)
                    picked = {"error": str(e)[:160]}
                job.line = ""
            chose = tastepick.sentence(picked) if raw is not None else ""
            sounds = with_sounds(made, clips, mx, fmt, fp) if want_sfx and not fp.get("plain") else []
            # the editor pass (agent.py): the first cut watched back and edited with the
            # editor's own tools, each change kept only when the taste model reads it better.
            # An AI-planned cut too (its chapter titles are captions, which the pass never
            # takes off); a copied reel's rhythm is the reel's, so that one is left alone
            edited = None
            if not fp.get("refs_used"):
                try:
                    from . import agent, board as bd, tastepick
                    m_ = tastepick.model_for(fmt) if agent.enabled() else None
                    if m_ is not None:
                        job.stage = "editing"
                        cat_ = bd.Catalog.from_clips(list(clips.values()))
                        board_ = tastepick.board_of(made, cat_)
                        if board_:
                            avoid = {s.split(":")[0] for s in (cut[0] if cut else set())}
                            edited = agent.run(board_, clips, cat_, fmt, m_, float(fp.get("duration") or 0.0),
                                               mx["period"] if mx else None, mx["track"] if mx else None, avoid=avoid,
                                               keep_order=(told or {}).get("order") == "time")
                except Exception as e:  # noqa: BLE001 -- the first cut stands, as made
                    print(f"agent: {e!r}; the first cut stands", file=sys.stderr)
                    edited = None
            remake.update(lines=lines, chosen=[c for c in ((picked or {}).get("chosen") or []) if c.get("name") != "today"],
                          clips=clips)
            job.result = {"ops": made, "music": mx, "fp": fp, "plan": plan, "taste": taste, "written": wrote,
                          "remake": None if chapters else remake,
                          "ai": ai, "taste_pick": picked, "deck": deck, "agent": edited,
                          "reply": say(plan, fp, mx, source, judged, ai, fmt) + (" Claude wrote the lines, in your voice." if wrote else "")
                          + (" " + chose if chose else "") + (" " + sfx.say(sounds) if sounds else "")}
            if check:
                job.stage = "checking"
                after = (edited or {}).get("ops")      # the editor pass lands before the check
                job.result["check"] = (check(job.result["ops"], mx["period"] if mx else None, after) if after
                                       else check(job.result["ops"], mx["period"] if mx else None))
            job.stage = "done"
        except Exception as e:  # noqa: BLE001 -- the dialog shows it; nothing was changed
            job.stage, job.error = "error", str(e)[:300]
        finally:
            try:
                if on_done:
                    on_done(job)
            except Exception as e:  # noqa: BLE001 -- the video was cut but couldn't be put on the edit: said, not left as "done"
                print(f"make: landing failed: {e!r}", file=sys.stderr)
                job.stage, job.error = "error", f"The video was made but something went wrong putting it on your timeline: {str(e)[:200]}"
            finally:
                job.landed = True

    threading.Thread(target=run, daemon=True).start()
    return job
