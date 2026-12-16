"""The vlog grammar: scenes, the three-shot rule, stillness.

Why this exists (2026-10-19, after the creator watched a made video: "the
cut is too random, it's not those pretty vlogs on YouTube"). Laid out shot
by shot, her cut was 28 singles of 0.6–1.1 s, grouped by 45-minute gaps,
every one chosen on its own worth and none on what sat next to it. The
vlogs she means do three things ours didn't (design/research 01, 06, and
the editing-craft reading of 2026-10-19):

1. **Scenes, not sessions.** A scene is a place and an activity: a new
   one when the GPS moves on or twenty minutes pass (brief.spots), not
   when forty-five minutes do. Four to seven scenes for a 90-second vlog.
2. **The three-shot rule.** Inside a scene the shots run wide → medium →
   close: the place, the person doing the thing, the detail (the plate,
   the cup, the hands, the face). Two look-alikes never sit together.
   A scene ends on a detail or a face, not on a passing street.
3. **Stillness.** The longest holds go to the stillest shots -- a window,
   a cup, a view -- and a handheld walk gets a short one, cut where the
   action ends.

Rewritten 2026-10-24 against what the good vlogs measured (house.py): the
3–6 s a shot of 2026-10-19 was a guess, and the real ones are quicker and
far less even -- b-roll at about 2 s, a second for a walk, a long rest on
one still shot per scene, talk to the lens held for its sentence and broken
up by cutaways, music stepping out while someone talks. Between 2026-10-23
and this date none of this ran: a merge kept a make.py without it.

What the index already knows is enough for all three: face area and face
count for shot size, labels for details, per-second motion for stillness,
GPS and capture time for scenes. Nothing new is read from the files.
Every threshold here is a prior until the creator says otherwise.
"""

from __future__ import annotations

import math
import os

import numpy as np

from . import brief, inner, select as sel, storyboard as sb

CLOSE_FACE = 0.06        # a face this big is a close shot
MEDIUM_FACE = 0.015      # a face this big is a medium shot
DETAIL = {"plate", "tableware", "utensil", "cup", "drinking_glass", "fork", "spoon", "cookware", "food", "dessert",
          "beverage", "plant", "foliage", "flower", "book", "document", "laptop", "computer", "keyboard", "pen",
          "office_supplies", "consumer_electronics", "art", "decoration", "frame", "textile", "jewelry", "hat", "shoe",
          "eyeglasses", "raw_glass", "appliance", "machine"}
WIDE = {"outdoor", "sky", "blue_sky", "cloudy", "night_sky", "land", "structure", "road", "path", "crosswalk", "grass",
        "fence", "conveyance", "portal", "interior_room", "window", "door", "stairs", "crowd"}
LOOKALIKE = 0.78         # embedding cosine: the same view again
STILL, BUSY = 15.0, 40.0 # per-second motion (index units): rest, and walking with the phone
STILL_HOLD, BUSY_HOLD = 1.3, 0.45   # around the house's b-roll length [priors]
REST = 2.6               # a scene's one still rest: this many b-roll lengths, inside the good side's held shots [prior]
MIN_HOLD_S, MAX_HOLD_S = 0.9, 16.0   # the good long vlogs' quick shots (p10 ~1 s) and held ones (p90 up to 16 s)
MAX_SCENES = 7
MIN_PICK_S = 1.5         # a shot filmed shorter than this can't hold even a quick b-roll beat (was 2.5 s
                         # while every shot held 3–6 s; the good vlogs' b-roll runs about 2 s, house.py)
LENGTH_OK = 0.9          # a vlog this close to the length asked for is left alone
ASK_MORE_MAX = 1.6       # ...else more moments are asked for, at most this many times over
FILL_HOOK = os.environ.get("VIBECUT_FILL_HOOK") == "1"   # cycle 32: a thin shoot's opening holds longer last; lost on both judges, off
FILL_MAX_S = 5.0         # when the shoot has no more moments, a b-roll shot may hold this long to reach
                         # the length promised -- inside the good vlogs' held shots (p90 up to 16 s) [prior]


def shot_size(s) -> str:
    """wide / medium / close, from what the index knows of the frame."""
    fa = float(getattr(s, "face_area", 0.0) or 0.0)
    top = [k for k, _ in sorted((getattr(s, "labels", None) or {}).items(), key=lambda kv: -kv[1])[:4]]
    if fa >= CLOSE_FACE or any(t in DETAIL for t in top[:2]):
        return "close"
    if fa >= MEDIUM_FACE or (getattr(s, "faces", 0) or 0) > 0:
        return "medium"
    return "wide"


def _sim(a, b) -> float:
    va, vb = getattr(a, "vec", None), getattr(b, "vec", None)
    if va is None or vb is None or getattr(va, "size", 0) == 0 or va.size != vb.size:
        return 0.0
    return float(np.dot(va, vb))


def sequence(picks: list[sel.Pick], talking: set[str] | None = None) -> list[sel.Pick]:
    """The three-shot order for one scene: wide, then medium, then close,
    each class in filming order; look-alikes kept apart; the scene ends on
    a close shot or a face when it has one; talk to the lens never runs into
    more talk while there is b-roll to cut away to (cutaways)."""
    if len(picks) <= 1:
        return list(picks)
    rank = {"wide": 0, "medium": 1, "close": 2}
    ordered = sorted(picks, key=lambda p: (rank[shot_size(p.shot)], p.shot.order))
    # keep look-alikes apart: a shot too like the one before it moves one place
    # on, once; when everything left looks the same there is nothing to do
    out: list[sel.Pick] = []
    pending = list(ordered)
    deferred: set[str] = set()
    while pending:
        nxt = pending.pop(0)
        if out and pending and nxt.shot.id not in deferred and _sim(out[-1].shot, nxt.shot) >= LOOKALIKE:
            deferred.add(nxt.shot.id)
            pending.insert(1, nxt)
            continue
        out.append(nxt)
    # end on a detail or a face
    last_close = next((i for i in range(len(out) - 1, -1, -1)
                       if shot_size(out[i].shot) == "close" or (getattr(out[i].shot, "faces", 0) or 0) > 0), None)
    if last_close is not None and last_close != len(out) - 1:
        out.append(out.pop(last_close))
    return cutaways(out, talking)


def _talks(p: sel.Pick, talking: set[str] | None) -> bool:
    return bool(talking) and p.shot.id in talking


def cutaways(order: list[sel.Pick], talking: set[str] | None) -> list[sel.Pick]:
    """Talk broken up by b-roll: the good vlogs hold someone talking to the
    lens, then cut away (house.py; "the longest talk with no cutaway" is one
    of the taste model's strongest signals). Two talking shots side by side
    get the nearest b-roll moved between them; the talk keeps its order, and
    the b-roll its own. Nothing moves when the scene is all talk or none."""
    if not talking or len(order) < 3:
        return list(order)
    talk = [p for p in order if _talks(p, talking)]
    roll = [p for p in order if not _talks(p, talking)]
    if not talk or not roll:
        return list(order)
    if all(not (_talks(a, talking) and _talks(b, talking)) for a, b in zip(order, order[1:])):
        return list(order)
    # open the way the scene opened (on b-roll when it did), then alternate
    # talk with as much b-roll as there is, the rest of the b-roll after
    out: list[sel.Pick] = []
    lead = not _talks(order[0], talking)
    gaps = len(talk) - 1 + (1 if lead else 0)
    share = [len(roll) // max(gaps, 1) + (1 if k < len(roll) % max(gaps, 1) else 0) for k in range(max(gaps, 1))]
    r = iter(roll)
    k = 0
    if lead:
        out.extend(next(r) for _ in range(share[k]))
        k += 1
    for i, t in enumerate(talk):
        out.append(t)
        if i < len(talk) - 1:
            out.extend(next(r) for _ in range(share[k] if k < len(share) else 0))
            k += 1
    out.extend(r)
    return out


def scenes(plan: sel.Plan, talking: set[str] | None = None) -> None:
    """Regroup the plan's picks into scenes in place: a stop of the day
    (brief.spots: a place, twenty minutes) is sequenced wide -> medium ->
    close on its own; stops are then folded, smallest neighbours first,
    into at most MAX_SCENES, and a folded scene keeps its stops in the
    order of the day -- breakfast never comes after the walk."""
    picks = [p for sess in plan.sessions for p in sess]
    if not picks:
        return
    where = brief.spots([p.shot for p in picks])
    groups: dict[int, list[sel.Pick]] = {}
    for p in picks:
        groups.setdefault(where.get(p.shot.id, 0), []).append(p)
    stops = [sequence(sorted(g, key=lambda p: p.shot.order), talking) for _, g in sorted(groups.items())]
    folded: list[list[list[sel.Pick]]] = [[st] for st in stops if st]
    while len(folded) > MAX_SCENES:
        i = min(range(len(folded) - 1), key=lambda j: sum(map(len, folded[j])) + sum(map(len, folded[j + 1])))
        folded[i:i + 2] = [folded[i] + folded[i + 1]]
    plan.stops = folded                       # the stops inside each scene: flow() reorders within one, never across
    plan.sessions = [[p for st in scene for p in st] for scene in folded]
    plan.titles = titles(plan.sessions)
    for i, sess in enumerate(plan.sessions):
        for p in sess:
            p.session = i


def titles(sessions: list[list[sel.Pick]]) -> list[str]:
    """A part's name: the time of day, and the clock when a day has two
    afternoons ("Afternoon", "Afternoon, 3 pm"); never "Part 4"."""
    out: list[str] = []
    for i, g in enumerate(sessions):
        when = g[0].shot.when if g else None
        if not when:
            out.append(f"Scene {i + 1}")
            continue
        name = sb.part_of_day(when)
        if any(t == name or t.startswith(name + ",") for t in out):
            h = when.hour % 12 or 12
            name = f"{name}, {h}{':%02d' % when.minute if when.minute else ''} {'am' if when.hour < 12 else 'pm'}"
        out.append(name)
    return out


_ACTS: dict[str, float] = {}   # shot id -> its movement read at frame rate, on the index's scale


def read_motion(clips: dict) -> int:
    """Each shot's movement read from its clip at full frame rate (inner.py's
    reading, the one the plan and the file are read with), put on the
    index's scale by rank within the shoot, so STILL / BUSY keep their
    meaning. The index's one-a-second reading ranked London's shots almost
    unlike the frame-rate one (rank correlation 0.34): its four clips of
    10-17 s, three of them steady, read as half-way to a walk and were cut
    to 1.3-2 s, so the long footage never held and every length sat at
    1.5-3 s (rhythm_spread 0.60 against the pros' 0.86; cycle 25). A clip
    with cuts of its own (a montage) keeps the index's reading: the motion
    between its pieces isn't the camera's. Any other clip unread = the whole
    shoot on the index's reading, as describe does. VIBECUT_FINE_HOLD=0 = the
    index's. Returns how many shots it read."""
    _ACTS.clear()
    if os.environ.get("VIBECUT_FINE_HOLD", "1") == "0" or not inner.fine_enabled():
        return 0
    idx, fine = {}, {}
    for cid, c in (clips or {}).items():
        r = inner.held(cid)
        if r is None:
            return 0
        if r.get("cuts"):
            continue
        mo, fps = np.asarray(r.get("motion") or [], dtype=float), float(r.get("fps") or 30.0)
        for sh in c.get("shots") or []:
            a, b = int(float(sh["start"]) * fps) + 1, int(float(sh["end"]) * fps)
            if b - a < 3:
                continue
            k = f"{cid}:{sh['index']}"
            idx[k], fine[k] = float(sh.get("activity", 0.0) or 0.0), float(np.median(mo[a:b]))
    if len(fine) < 3:
        return 0
    keys = list(fine)
    scale = np.sort([idx[k] for k in keys])
    order = np.argsort(np.argsort([fine[k] for k in keys], kind="stable"), kind="stable")
    q = order / max(len(keys) - 1, 1)
    _ACTS.update({k: float(np.quantile(scale, qq)) for k, qq in zip(keys, q)})
    return len(keys)


JUMP_PIECE_S = 0.8       # each side of a jump cut at least this long: a beat to see where we are [prior]
JUMP_SKIP_MIN, JUMP_SKIP_MAX = 1.5, 4.0   # time left out mid-shot: less reads as a stutter [priors]
JUMP_WHOLE = True        # pieces may come from the whole clip, past the rough cut's window
JUMP_SHARE = 0.15        # at most this share of the body's shots get one (the pros' joins: 19% jumps)


def jump_cuts(plan: sel.Plan, clips: dict, talking: set[str] | None = None) -> int:
    """A long steady b-roll clip told in two pieces with its slow middle left
    out: the jump cut, the commonest join inside a take in the pros' vlogs
    (19% of their joins, ours 3% on London; the critic's second-biggest gap,
    cycle 26). The camera holds still, so across the cut the place stays and
    only time moves on. Only where the clip has the footage (the shot plus
    JUMP_SKIP_MIN past it), its frame-rate reading shows no cuts of its own
    and a camera that holds still (vlog.activity under STILL: at 17.7 the one London jump read as a plain cut), and never on
    talk or a laugh (their words run on), the hook, the teaser or the
    sign-off. Sets Pick.skip; remix.pieces_of lays out the two pieces. The
    pick's length is unchanged. Off by default (VIBECUT_JUMP=1 = on): on
    London (cycle 26) the file read the jumps (joins_jump 3 -> 9%) but both
    judges fell (wide beat sheet 7.57 -> 6.96, network 8.09 -> 6.19); with
    the rough cut's window only, one shot qualified, read as a plain cut and
    lost too (7.35 / 7.79). Returns how many."""
    if os.environ.get("VIBECUT_JUMP", "0") != "1":
        return 0
    body = [p for sess in plan.sessions for p in sess]
    cands = []
    for p in body:
        p.skip, p.span = 0.0, None
        r = inner.held(p.shot.clip_id)
        if (r is None or r.get("cuts") or _talks(p, talking) or laughs(p, clips)
                or getattr(p, "job", None) == "signoff" or activity(p.shot) >= STILL):
            continue
        # the whole clip as filmed, not only the rough cut's window: the trim keeps
        # about what a shot shows (London: every window within 0.1 s of its pick),
        # so a jump's second piece comes from past it, in a clip whose camera holds
        whole = float((clips.get(p.shot.clip_id) or {}).get("duration") or (p.shot.end - p.shot.start))
        p.span = (0.0, whole) if JUMP_WHOLE else None
        lo, hi = p.span or (float(p.shot.start), float(p.shot.end))
        d, room = p.duration, (hi - lo) - p.duration
        if d < 2 * JUMP_PIECE_S or room < JUMP_SKIP_MIN:
            continue
        cands.append((activity(p.shot), -room, id(p), p, min(JUMP_SKIP_MAX, room)))
    n = int(round(JUMP_SHARE * len(body)))
    for *_, p, skip in sorted(cands)[:n]:
        p.skip = round(skip, 3)
    return min(n, len(cands))


RUN_PIECE_S = 0.9        # the pros' quiet b-roll jumps sit on pieces of 0.9 s median (other quiet cuts 1.8 s; cycle 27)
RUN_MAX = 4              # ...in runs: 79 of 211 runs of quiet jumps are 2-5 long
RUN_ROOM_S = 3.0         # the clip has at least this much past the pick to spread over


def jump_runs(plan: sel.Plan, clips: dict, talking: set[str] | None = None) -> int:
    """A long b-roll clip told as a run of quick pieces spread over the whole
    take (jumps inside one take, the place held, time moving on). Measured on
    the pros (cycle 27, 104 described vlogs): 1,838 jump joins, 56% with no
    talk on either side and 28% with neither talk nor a face; those sit on
    pieces of 0.9 s median against 1.8 s for their other quiet cuts, often
    in runs. Same exclusions as jump_cuts; any movement (the pros' jumps are
    split about evenly between still and moving shots). Sets Pick.pieces.
    Off by default (VIBECUT_JUMP=2 = on). Returns how many."""
    if os.environ.get("VIBECUT_JUMP", "0") != "2":
        return 0
    body = [p for sess in plan.sessions for p in sess]
    cands = []
    for p in body:
        p.pieces, p.span = 0, None
        r = inner.held(p.shot.clip_id)
        if (r is None or r.get("cuts") or _talks(p, talking) or laughs(p, clips)
                or getattr(p, "job", None) == "signoff"):
            continue
        whole = float((clips.get(p.shot.clip_id) or {}).get("duration") or 0.0)
        d = p.duration
        n = max(2, min(RUN_MAX, int(round(d / RUN_PIECE_S))))
        if d < 2 * JUMP_PIECE_S or whole - d < RUN_ROOM_S:
            continue
        cands.append((-(whole - d), id(p), p, n, whole))
    k = int(round(JUMP_SHARE * len(body)))
    for *_, p, n, whole in sorted(cands)[:k]:
        p.pieces, p.span = n, (0.0, whole)
    return min(k, len(cands))


def forget_motion() -> None:
    """Back to the index's reading for every shot."""
    _ACTS.clear()


def activity(s) -> float:
    """A shot's movement: frame-rate (read_motion) where read, else the index's."""
    v = _ACTS.get(getattr(s, "id", ""))
    return float(v if v is not None else (getattr(s, "activity", 0.0) or 0.0))


def stillness(s) -> float:
    """How much longer (or shorter) a shot may hold than the median: still
    frames rest, handheld walks don't."""
    a = activity(s)
    if a < STILL:
        return STILL_HOLD
    # between rest and a walk the hold shortens with the movement, so a
    # shoot's lengths spread like the good vlogs' instead of sitting on one
    return float(np.interp(a, [STILL, BUSY], [1.0, BUSY_HOLD]))


def _house(fp: dict) -> dict:
    from . import house
    return fp.get("house") or house.measured("long")


def rest_of(sess: list[sel.Pick], talking: set[str] | None) -> sel.Pick | None:
    """The scene's one long rest: its stillest b-roll shot, if any is still."""
    still = [p for p in sess if not _talks(p, talking) and activity(p.shot) < STILL]
    return min(still, key=lambda p: activity(p.shot)) if still else None


LAUGH_S = 1              # a heard second of laughter (worth.py's reading)...
LAUGH_MEAN = 0.3         # ...or this much laughter on average over the shot (the taste model's LAUGH_ON)


def laughs(p: sel.Pick, clips: dict | None) -> bool:
    """Someone laughs in this shot, as either reading hears it."""
    from . import worth
    rec = (clips or {}).get(p.shot.clip_id)
    if not rec:
        return False
    secs = worth._secs(rec, "laughter", p.shot.start, p.shot.end)
    return worth._count(rec, "laughter", p.shot.start, p.shot.end) >= LAUGH_S or (
        len(secs) > 0 and float(np.mean(secs)) >= LAUGH_MEAN)


def hold_for(p: sel.Pick, h: dict, c: float, rest: bool, talking: set[str] | None, laugh: bool = False) -> float:
    """One shot's hold, the way the good vlogs hold that kind of shot
    (house.py): talk to the lens its sentence (at least the house's talk
    length, the whole shot as filmed up to their held shots), a laugh the
    same (the taste model: good vlogs hold a laugh 1.5x, ours cut it to
    0.4x), a scene's still rest REST b-roll lengths, other b-roll the
    house's b-roll length by its stillness (a walk about a second). `c` is
    the arc's curve here."""
    if _talks(p, talking) or laugh:
        whole = float(p.shot.end - p.shot.start)
        return float(np.clip(max(whole, h["talk_s"]), MIN_HOLD_S, min(MAX_HOLD_S, h["held_s"])))
    base = h["broll_s"] * c
    want = base * REST if rest else base * stillness(p.shot)
    return float(np.clip(want, MIN_HOLD_S, MAX_HOLD_S))


def breathe(plan: sel.Plan, clips: dict, fp: dict, talking: set[str] | None = None) -> dict:
    """Give every pick a hold by what it is (hold_for), with the arc's curve
    for where it sits; cut in where the action is (select.window). The pace
    word moves every hold with the house median. Returns a small report."""
    seq = [p for sess in plan.sessions for p in sess]
    n = max(len(seq), 1)
    read_motion(clips)
    h = dict(_house(fp))
    scale = float(fp.get("median_s") or h["shot_s"]) / float(h["shot_s"] or 1.0)
    h["broll_s"] = h["broll_s"] * scale
    curve = fp.get("curve") or [1.0] * 5
    rests = {id(r) for r in (rest_of(sess, talking) for sess in plan.sessions) if r is not None}
    # a chapter's payoff (beats.py) holds at least as long as the pros hold theirs:
    # about 1.3 of their typical shot in a long vlog
    payoff_x = None
    if any(getattr(p, "job", None) == "payoff" for p in seq):
        from . import beats
        payoff_x = beats.measured(h.get("group") or "long")["payoff_hold"]
    held, short, talk = 0, 0, 0
    k = 0
    for sess in plan.sessions:
        for p in sess:
            pos = (k + 0.5) / n
            c = float(np.interp(pos * (len(curve) - 1), range(len(curve)), curve))
            want = hold_for(p, h, c, id(p) in rests, talking, laughs(p, clips))
            if payoff_x and getattr(p, "job", None) == "payoff" and not _talks(p, talking):
                want = float(np.clip(max(want, float(fp.get("median_s") or h["shot_s"]) * c * payoff_x),
                                     MIN_HOLD_S, MAX_HOLD_S))
            p.start, p.end, p.short = sel.window(clips, p.shot, want)
            held += id(p) in rests
            talk += _talks(p, talking)
            short += p.short
            k += 1
    return {"shots": len(seq), "rests": held, "talk": talk, "filmed_too_short": short,
            "broll_s": round(h["broll_s"], 2)}


def fill(plan: sel.Plan, clips: dict, target: float, talking: set[str] | None = None) -> float:
    """A thin shoot: every moment is already in and the vlog still runs
    short of the length the setup promised (2026-10-25: "about 50 seconds"
    became 29). Hold the b-roll longer, up to FILL_MAX_S each and never
    past what was filmed, the stillest first -- a held still shot rests, a
    held walk drags. Talk keeps its sentence. Returns the seconds added."""
    short = target - plan.duration
    if short <= 0.05:
        return 0.0
    added = 0.0
    seq = [p for sess in plan.sessions for p in sess if not _talks(p, talking)]
    seq.sort(key=lambda p: activity(p.shot))
    # shared in even rounds, the stillest first within a round: poured into the
    # stillest shot up to FILL_MAX_S, one still shot sat at 5-7 s among 1-3 s ones
    # (London benchmark, cycle 11), which the taste model reads as a stall
    stuck: set[int] = set()
    for _ in range(len(seq) + 1):
        open_ = [p for p in seq if id(p) not in stuck]
        if not open_ or added >= short - 0.05:
            break
        each = (short - added) / len(open_)
        for p in open_:
            room = min(FILL_MAX_S, float(p.shot.end - p.shot.start)) - p.duration
            if room <= 0.05:
                stuck.add(id(p))
                continue
            before = p.duration
            p.start, p.end, p.short = sel.window(clips, p.shot, before + min(room, each))
            if p.duration - before <= 0.01:
                stuck.add(id(p))
            added += p.duration - before
            if added >= short - 0.05:
                break
    # every body shot is held as long as it was filmed and the video is still
    # short: the opening holds longer too (four clips, cycle 32: the hook held
    # 3 s of a 5.4 s clip while every other shot ran whole). Last, so on any
    # shoot with spare b-roll the hook keeps its own length.
    if FILL_HOOK:
        for p in plan.hook:
            if added >= short - 0.05 or _talks(p, talking):
                continue
            room = min(FILL_MAX_S, float(p.shot.end - p.shot.start)) - p.duration
            if room > 0.05:
                before = p.duration
                p.start, p.end, p.short = sel.window(clips, p.shot, before + min(room, short - added))
                added += p.duration - before
    return round(added, 3)


def reach(shots: list, vision: bool = True) -> float:
    """How long a vlog Make can run on this footage: every shot it can pick
    (filmed at least MIN_PICK_S, look-alikes once), each held at most
    FILL_MAX_S. The setup promises no more than this (brief.length_for)."""
    kept: list = []
    for s in sorted(shots, key=lambda s: s.score, reverse=True):
        if s.end - s.start < MIN_PICK_S or (vision and any(brief.alike(s, k) for k in kept)):
            continue
        kept.append(s)
    return float(sum(min(FILL_MAX_S, s.end - s.start) for s in kept))


def describe(plan: sel.Plan) -> str:
    sizes = [[shot_size(p.shot) for p in sess] for sess in plan.sessions]
    return f"{len(plan.sessions)} scenes, " + "; ".join("→".join(x[0] for x in s) for s in sizes if s)


# --------------------------------------------------------------------------
# 5. continuity between neighbours: inside a scene, the light flows
# --------------------------------------------------------------------------

MAX_FLOW = 8             # scenes longer than this keep their three-shot order (the search would be guesswork)
LOOKALIKE_PEN = 1.5      # a look-alike next to its twin costs more than any lighting jump
END_PEN = 1.0            # a scene that could end on a detail or a face but doesn't


def _side(p: sel.Pick, clips: dict):
    """The pick as the cut checker sees it (seams.side), or None."""
    from . import seams
    s = p.shot
    try:
        return seams.side({"kind": "shot", "clip_id": s.clip_id, "shot_id": s.id, "key": s.id,
                           "src_start": p.start, "src_end": p.end}, clips)
    except Exception:  # noqa: BLE001 -- a clip the checker can't read is just unmeasured
        return None


def _pair(sides: dict, a, b, cache: dict) -> float:
    from cutgrammar import joins
    if a is None or b is None or sides.get(a.shot.id) is None or sides.get(b.shot.id) is None:
        return 0.0
    k = (a.shot.id, b.shot.id)
    if k not in cache:
        fs = joins.measure(sides[a.shot.id], sides[b.shot.id])
        joins.gate(fs, {"meta", "still", "audio"})
        cache[k] = joins.cost(fs)
    return cache[k]


def _closes(p: sel.Pick) -> bool:
    return shot_size(p.shot) == "close" or (getattr(p.shot, "faces", 0) or 0) > 0


TALK_RUN_PEN = 2.0       # two talking shots side by side when b-roll could sit between them


def flow(plan: sel.Plan, clips: dict, talking: set[str] | None = None) -> int:
    """Within each scene, among the orders that keep wide -> medium -> close,
    take the one whose cuts are smoothest by the joins checker (brightness,
    colour, energy, loudness steps), with look-alikes apart and the scene
    still ending on a detail or a face. Returns how many scenes moved."""
    import itertools
    moved = 0
    stops = getattr(plan, "stops", None) or [[sess] for sess in plan.sessions]
    flat = [p for scene in stops for st in scene for p in st]
    for scene in stops:
        for k, sess in enumerate(scene):
            if not 2 <= len(sess) <= MAX_FLOW:
                continue
            moved += _flow_stop(sess, scene, k, flat, clips, plan, talking)
    plan.sessions = [[p for st in scene for p in st] for scene in stops]
    return moved


def _flow_stop(sess: list[sel.Pick], scene: list[list[sel.Pick]], k: int, flat: list[sel.Pick], clips: dict, plan: sel.Plan,
               talking: set[str] | None = None) -> int:
    import itertools
    sides = {p.shot.id: _side(p, clips) for p in sess}
    if not any(sides.values()):
        return 0
    rank = {"wide": 0, "medium": 1, "close": 2}
    tiers = [[p for p in sess if rank[shot_size(p.shot)] == t] for t in range(3)]
    can_close = any(_closes(p) for p in sess)
    can_cut_away = any(_talks(p, talking) for p in sess) and any(not _talks(p, talking) for p in sess)
    cache: dict = {}
    i0 = flat.index(sess[0])
    before = flat[i0 - 1] if i0 > 0 else (plan.hook[-1] if plan.hook else None)
    after = flat[i0 + len(sess)] if i0 + len(sess) < len(flat) else None
    for q in (before, after):
        if q is not None and q.shot.id not in sides:
            sides[q.shot.id] = _side(q, clips)
    if True:
        def total(order: list[sel.Pick]) -> float:
            c = _pair(sides, before, order[0], cache) + _pair(sides, order[-1], after, cache)
            for x, y in zip(order, order[1:]):
                c += _pair(sides, x, y, cache)
                if _sim(x.shot, y.shot) >= LOOKALIKE:
                    c += LOOKALIKE_PEN
                if can_cut_away and _talks(x, talking) and _talks(y, talking):
                    c += TALK_RUN_PEN
            if can_close and not _closes(order[-1]):
                c += END_PEN
            return c

        best, best_c = list(sess), total(sess)
        for perm in itertools.product(*(itertools.permutations(t) if t else [()] for t in tiers)):
            order = [p for tier in perm for p in tier]
            c = total(order)
            if c < best_c - 1e-6:
                best, best_c = order, c
        if [p.shot.id for p in best] != [p.shot.id for p in sess]:
            scene[k] = best
            return 1
    return 0


# --------------------------------------------------------------------------
# 6. music phrases as scenes: a scene change lands on a phrase, not every cut on a beat
# --------------------------------------------------------------------------

PHRASE_BEATS = 16        # four bars: where a track's phrases turn [prior]
HALF_PHRASE = 8          # a scene shorter than a phrase lands on two bars


def _room(p: sel.Pick, clips: dict, grow: bool) -> float:
    """How far a shot's end can move: out to the end of what was filmed (of
    the piece it ends in, when the clip holds cuts of its own: inner.py, so
    no sliver of the next piece comes in), in to the shortest hold."""
    if not grow:
        return max(0.0, p.end - p.start - MIN_HOLD_S)
    end = p.shot.end
    if inner.enabled():
        for a, b in inner.pieces(clips.get(p.shot.clip_id) or {}, p.shot.start, p.shot.end):
            if a < p.end - 1e-3 <= b:
                end = min(end, b)
                break
    return max(0.0, end - p.end)


def _spread(sess: list[sel.Pick], left: float, clips: dict, talking: set[str] | None) -> float:
    """Slack to a phrase, shared by the scene's shots in even steps (each as
    far as its footage goes) rather than poured onto one: on the London
    benchmark (cycle 11) a whole bar landed on a single shot, held 7 s between
    shots of 1-3 s, which reads as a stall. Talk keeps its sentence. Returns
    what couldn't be placed."""
    grow = left > 0
    for _ in range(len(sess) + 1):
        if abs(left) < 1e-3:
            break
        open_ = [p for p in sess if not _talks(p, talking) and _room(p, clips, grow) > 1e-3]
        if not open_:
            break
        each = abs(left) / len(open_)
        for p in reversed(open_):
            give = min(each, _room(p, clips, grow), abs(left))
            p.end = round(p.end + (give if grow else -give), 3)
            left -= give if grow else -give
    return left


TEASE_MIN_S = 0.6       # the quickest glimpse a loosened teaser keeps [prior]
GRID_AWAY_S = 0.07      # a loosened glimpse at least this far from the half-beat grid (the critic's GRID_TOL 0.04)
TEASE_RAMP = 1.3        # the first glimpse this much longer than the middle one, the last as much shorter [prior]


def loosen_teaser(teaser: list[sel.Pick], period: float) -> bool:
    """Only the teaser as a whole must be whole beats (the drop lands at its
    end); inside it the glimpses quicken into the drop, each a little shorter
    than the one before. Every glimpse a whole number of beats was a
    metronome: on London (cycle 22) four to six glimpses of exactly 1.17 s,
    most of the vlog's lengths on the grid (31-41% against the pros' 18%).
    Lengths by stillness (as make.loosen does for a short) were tried first:
    the grid share fell but neighbours swung quick / held / quick, which the
    critic reads against it (rhythm_alternation; cycle 23), so a smooth ramp.
    Off by default (VIBECUT_TEASE_LOOSE=1): on London (cycle 23) the grid
    share fell (beat sheet 31 -> 25%, scene grammar 41 -> 14%) but the
    critic read the quickening as swinging lengths (rhythm_alternation):
    beat sheet with the pass off 4.07 -> 3.47 (network 5.23 -> 5.17), tall
    with the pass 4.96 -> 0.86; only the scene grammar rose (10.79 -> 10.80,
    network 8.76 -> 9.65).
    Falls back to the whole-beat glimpses when their seconds can't give it.
    Returns whether it loosened."""
    if len(teaser) < 2 or not period or os.environ.get("VIBECUT_TEASE_LOOSE", "0") != "1":
        return False
    total = sum(p.duration for p in teaser)
    keep = [(p.start, p.end) for p in teaser]
    rooms = [p.room or (p.shot.start, p.shot.end) for p in teaser]
    n = len(teaser)
    wants = [TEASE_RAMP ** (1 - 2 * i / (n - 1)) for i in range(n)]
    k = total / sum(wants)
    lengths = [w * k for w in wants]
    # a ramp centred on a whole-beat glimpse puts its middle back on the grid: each
    # glimpse but the last steps off the nearest half-beat, the last takes the rest
    u = period / 2
    for i in range(n - 1):
        off = lengths[i] - round(lengths[i] / u) * u
        if abs(off) < GRID_AWAY_S:
            lengths[i] += (GRID_AWAY_S - off) if off >= 0 else (-GRID_AWAY_S - off)
    lengths[-1] = total - sum(lengths[:-1])
    for p, want, (lo, hi) in zip(teaser, lengths, rooms):
        want = float(np.clip(want, TEASE_MIN_S, hi - lo))
        mid = (p.start + p.end) / 2
        p.start = round(max(lo, min(mid - want / 2, hi - want)), 3)
        p.end = round(p.start + want, 3)
    # what rounding and the rooms left: to the glimpses with seconds to spare
    for _ in range(len(teaser) + 1):
        left = round(total - sum(p.duration for p in teaser), 4)
        if abs(left) < 5e-4:
            break
        if left > 0:
            open_ = [(p, r) for p, r in zip(teaser, rooms) if (r[1] - r[0]) - p.duration > 1e-3]
        else:
            open_ = [(p, r) for p, r in zip(teaser, rooms) if p.duration - TEASE_MIN_S > 1e-3]
        if not open_:
            break
        for p, (lo, hi) in open_:
            if left > 0:
                give = min(left, (hi - lo) - p.duration)
                grow_end = min(give, hi - p.end)
                p.end = round(p.end + grow_end, 4)
                p.start = round(p.start - (give - grow_end), 4)
            else:
                give = min(-left, p.duration - TEASE_MIN_S)
                p.end = round(p.end - give, 4)
                give = -give
            left = round(left - give, 4)
            if abs(left) < 5e-4:
                break
    if abs(total - sum(p.duration for p in teaser)) > 2e-3:
        for p, (a, b) in zip(teaser, keep):
            p.start, p.end = a, b
        return False
    return True


def phrase(plan: sel.Plan, clips: dict, period: float, fp: dict | None = None,
           talking: set[str] | None = None) -> dict:
    """The hook ends on a whole beat (so the drop lands), and every scene
    runs a whole number of phrases: its b-roll stretches or shrinks together,
    within the hold clamp, and what's left goes to the closing shot. Talk to
    the lens keeps its sentence. Shots inside a scene fall where the action
    ends, not on a beat."""
    # a teaser's glimpses (make.teaser): each a whole number of beats, quick, inside the seconds it was
    # given -- so the drop, at the teaser's end, lands on a beat
    for p in plan.teaser:
        beats = max(1, int(round(p.duration / period)))
        lo, hi = p.room or (p.shot.start, p.shot.end)
        want = min(beats * period, hi - lo)
        p.start = round(max(lo, min(p.start, hi - want)), 3)
        p.end = round(p.start + want, 3)
    loosen_teaser(plan.teaser, period)
    for p in plan.hook:
        if p.fixed:
            continue
        beats = max(2, int(round(p.duration / period)))
        p.start, p.end, p.short = sel.window(clips, p.shot, beats * period)
        if abs(p.duration / period - round(p.duration / period)) * period > 0.02:
            # the clip is shorter than the beats asked (a 2-3 s Live Photo): fewer
            # beats it does have, so the drop still lands (2026-12-06 benchmark)
            p.start, p.end, p.short = sel.window(clips, p.shot, max(1, math.floor(p.duration / period)) * period)
    report = {"scenes": 0, "on_phrase": 0}
    if any(p.fixed for p in plan.picks):
        # the AI editor's cut (editorial.py): every window is its own decision on real seconds, so no
        # scene is stretched onto a phrase; an out point already within a few frames of the grid lands on it
        from . import editorial
        for p in plan.picks:
            if p.fixed and not _talks(p, talking):
                editorial.nudge(p, period / 2)
        return report
    # a scene rounds up to its next phrase while the video is short of its length, so
    # the beat fit doesn't take back what was promised (50 s asked, 32 cut, 29 after the fit)
    short = float((fp or {}).get("duration") or 0.0) - plan.duration
    for sess in plan.sessions:
        if not sess:
            continue
        report["scenes"] += 1
        total = sum(p.duration for p in sess)
        unit = (PHRASE_BEATS if total >= 0.75 * PHRASE_BEATS * period else HALF_PHRASE) * period
        n = total / unit
        want_total = max(unit, (math.ceil(n - 0.05) if short > 0.25 * unit else round(n)) * unit)
        rest = rest_of(sess, talking)
        keep = lambda p: _talks(p, talking) or p is rest or laughs(p, clips)  # noqa: E731 -- held as held
        fixed = sum(p.duration for p in sess if keep(p))
        factor = (want_total - fixed) / (total - fixed) if total - fixed > 0 else 1.0
        for p in sess:
            if keep(p):
                continue
            want = float(np.clip(p.duration * factor, MIN_HOLD_S, MAX_HOLD_S))
            p.start, p.end, p.short = sel.window(clips, p.shot, want)
        left = want_total - sum(p.duration for p in sess)
        left = _spread(sess, left, clips, talking)
        if left > 0.05:
            # the footage couldn't stretch to the phrase (short clips): the scene
            # ends on the whole beat before instead, taken off the closing shots,
            # so the scene change still lands on the music (2026-12-06 benchmark:
            # on 2-3 s Live Photos, scene changes sat up to 290 ms off the beat)
            have = sum(p.duration for p in sess)
            cut = have - max(1, math.floor(have / period + 1e-6)) * period
            _spread(sess, -cut, clips, talking)     # shared, not all off the last shot
        if abs(sum(p.duration for p in sess) - want_total) < 0.05:
            report["on_phrase"] += 1
        short -= sum(p.duration for p in sess) - total
    report["alternated"] = alternate(plan, clips, talking, period)
    return report


HELD_X = 1.6             # a shot this many times the video's median shot reads as held (taste/model.py HELD)


def alternate(plan: sel.Plan, clips: dict, talking: set[str] | None = None, period: float | None = None) -> int:
    """No two held shots side by side inside a scene: the second gives its
    extra seconds to the scene's ordinary shots, so the scene (and its
    phrase) keeps its length. The good vlogs hold one shot after quicker ones
    (the taste model's run_then_hold, rhythm_alternation); on the London
    benchmark (cycle 13) the scene grammar held four in a row (2.2, 3.6, 4.0,
    6.5 s), the run the critic's grammar found least like the pros. Talk, a
    laugh and the scene's rest keep their holds. When the others have no
    footage to take the seconds (Live Photos used whole), the held shot is
    shortened anyway by whole beats (`period`), so the scene change stays on
    the music. Off by default (VIBECUT_ALTERNATE=1): on London (cycle 13) it
    scored lower on both judges (8.35 -> 6.85, network 7.49 -> 6.58).
    Returns how many shots gave seconds."""
    if os.environ.get("VIBECUT_ALTERNATE", "0") != "1":
        return 0
    body = [p for sess in plan.sessions for p in sess]
    if len(body) < 3:
        return 0
    # held against the whole video's median shot, the teaser's glimpses and the hook
    # included, as a viewer (and the critic's reader) measures it
    every = [*plan.teaser, *plan.hook, *body]
    held = HELD_X * float(np.median([p.duration for p in every]))
    moved = 0
    for sess in plan.sessions:
        rest = rest_of(sess, talking)
        keep = lambda p: _talks(p, talking) or p is rest or laughs(p, clips)  # noqa: E731
        for i in range(1, len(sess)):
            a, b = sess[i - 1], sess[i]
            if a.duration <= held or b.duration <= held:
                continue
            give = b if not keep(b) else a if not keep(a) else None
            if give is None:
                continue
            x = give.duration - 0.95 * held
            if x <= 0.05:
                continue
            takers = [p for p in sess if p is not give and p.duration < held and not keep(p)]
            give.end = round(give.end - x, 3)
            left = _spread(takers, x, clips, talking) if takers else x
            if left > 1e-3:
                # what the others couldn't take: dropped in whole beats, the rest back
                drop = math.floor(left / period + 1e-6) * period if period else 0.0
                give.end = round(give.end + left - drop, 3)
                left -= drop
            moved += left < x - 0.05
    return moved


# --------------------------------------------------------------------------
# 7. natural sound up front: the place's own sound carries, music rises on a scene change
# --------------------------------------------------------------------------

MUSIC_GAIN = 0.5         # the bed at a scene change [prior]
SETTLE = 0.6             # ...and this share of it inside the scene: about a third under the place's sound
SWELL_S = 2.0            # how long the music stays up as a scene opens


def swells(plan: sel.Plan) -> list[list[float]]:
    """Duck entries in edit seconds: inside every scene the music settles to
    SETTLE of its gain; around each scene change it is at full. Talking
    ducks (bed.ducks) sit under these; the mixer takes the quieter."""
    out: list[list[float]] = []
    t = sum(p.duration for p in plan.teaser) + sum(p.duration for p in plan.hook)
    for sess in plan.sessions:
        if not sess:
            continue
        a, b = t + SWELL_S, t + sum(p.duration for p in sess) - SWELL_S
        if b - a >= 1.0:
            out.append([round(a, 3), round(b, 3), SETTLE])
        t += sum(p.duration for p in sess)
    return out


TALK_OUT = 0.05          # music while someone talks to the lens: out, as in the good vlogs (house.py:
                         # a median 2% of their talking time has music under it) [prior]
TALK_EASE_S = 0.4        # it leaves just before the first word and comes back just after the last


def talk_out(board: dict, talking: set[str] | None) -> list[list[float]]:
    """Duck entries in edit seconds: the music steps out under every talking
    stretch (bed.ducks' stretches, at TALK_OUT, eased in and out)."""
    from . import bed
    out = []
    for a, b, _g in bed.ducks(board, talking or set()):
        out.append([round(max(0.0, a - TALK_EASE_S), 3), round(b + TALK_EASE_S, 3), TALK_OUT])
    return out


PLACE_OVER_DB = 3.0      # a shot's own sound may sit this far over the edit's middle place sound [prior]
PLACE_MIN_GAIN = 0.25    # ...and is never turned down further than this (-12 dB): the place still sounds [prior]


def _level_db(path: str, a: float, b: float) -> float | None:
    from . import audiomix
    try:
        x = audiomix.decode(path) if os.path.isfile(path) else None
    except OSError:      # moved or unreadable since it was indexed: its level is unknown, not a failed Make
        x = None
    if x is None:
        return None
    i, j = int(a * audiomix.SR), int(b * audiomix.SR)
    seg = np.asarray(x[max(0, i):max(i + 1, j)], np.float32)
    if not seg.size:
        return None
    return float(10 * np.log10(float(np.mean(seg ** 2)) + 1e-12))


def place_levels(board: dict, clips: dict, talking: set[str] | None) -> list[dict]:
    """set_shot gain ops: the place's own sound evened out, loud shots only
    turned down. Phone clips of one day differ by 30 dB and more in their own
    sound (London: a quiet room at -44 dB, a street at -10), so with the music
    at one level a loud street buried the song (cycle 22, KNOWN_ISSUES 26)
    and a jump in loudness at the cut is itself an amateur tell. A shot of
    someone talking keeps its sound as filmed; nothing is turned up, so a
    quiet room's hiss never is."""
    from . import timeline
    talking = talking or set()
    lv = []
    for it in timeline.layout(board):
        if it["kind"] != "shot" or it["shot_id"] in talking or it.get("freeze"):
            continue
        c = clips.get(it["clip_id"]) or {}
        if not c.get("path"):
            continue
        d = _level_db(c["path"], float(it["src_start"]), float(it["src_end"]))
        if d is not None and d > -70:
            lv.append((it["key"], d))
    if len(lv) < 3:
        return []
    cap = float(np.median([d for _k, d in lv])) + PLACE_OVER_DB
    out = []
    for k, d in lv:
        if d > cap:
            g = max(PLACE_MIN_GAIN, 10 ** ((cap - d) / 20))
            out.append({"op": "set_shot", "shot": k, "gain": round(g, 3)})
    return out


TAIL_TRIM = os.environ.get("VIBECUT_TAIL_TRIM", "0") == "1"   # ...by shortening the shot where sliding can't
TAIL_KEEP_S = 1.0        # never below this
TAIL_S = 0.5             # footage left past a shot's out-point so its sound can run on (audiomix.CARRY_S)


def leave_tails(plan: sel.Plan, clips: dict, talking: set[str] | None = None) -> int:
    """Slide a shot's window earlier in its clip so TAIL_S of footage is left
    after it, the sound an L cut runs on under the next shot. A phone clip is
    used to its last frame (fill takes all it has), and an L cut with nothing
    past the cut is a plain cut: on London 10 of 11 were (TASKS 3, cycle 30).
    The length is kept: only seconds before the window are given up, never
    the shot's own. Not for talk (its words were placed), the hook, the
    teaser or the video's last shot. Off by default (VIBECUT_TAILS=1 = on):
    on London every shot already starts at its clip's first frame, so
    sliding moved nothing (same edit, 7.57 / 8.09), and shortening instead
    (VIBECUT_TAIL_TRIM=1) lost on both judges (5.11 / 6.30), cycle 30.
    Returns how many moved."""
    if os.environ.get("VIBECUT_TAILS", "0") != "1":
        return 0
    body = [p for sess in plan.sessions for p in sess]
    moved = 0
    for p in body[:-1]:
        if _talks(p, talking) or getattr(p, "skip", 0) or getattr(p, "pieces", 0):
            continue
        dur = float((clips.get(p.shot.clip_id) or {}).get("duration") or 0.0)
        hi = min(dur, float(p.shot.end)) if dur else float(p.shot.end)
        tail = hi - p.end
        if tail >= TAIL_S:
            continue
        shift = min(TAIL_S - tail, p.start - float(p.shot.start))
        if shift > 0.01:
            p.start, p.end = round(p.start - shift, 3), round(p.end - shift, 3)
            moved += 1
            tail += shift
        if TAIL_TRIM and tail < TAIL_S and p.duration - (TAIL_S - tail) >= TAIL_KEEP_S:
            p.end = round(p.end - (TAIL_S - tail), 3)
            moved += 1
    return moved


SONG_IN_SHOT = 0.5     # a shot whose own sound is music this share of its seconds (sound.json)...
SONG_GAIN = 0.25       # ...plays it this low under the vlog's song [prior]


def no_second_song(plan: sel.Plan, clips: dict, talking: set[str] | None = None) -> list[dict]:
    """set_shot gain ops: a shot whose own sound is a song (a cafe's
    speakers, a store) under the vlog's song is two songs at once; on her
    day 4 shots of 30, her own sound at full and the song at half. That
    shot's sound goes down, unless someone talks in it (her voice matters
    more than the clash)."""
    from . import tempo
    out = []
    for p in (q for sess in plan.sessions for q in sess):
        rec = (clips or {}).get(p.shot.clip_id) or {}
        if p.shot.id in (talking or set()):
            continue
        music = tempo._secs(rec, "music", p.start, p.end)
        voice = tempo._secs(rec, "voice", p.start, p.end)
        if music and np.mean(np.asarray(music) >= 0.45) >= SONG_IN_SHOT and not (voice and np.mean(voice) >= 0.45):
            out.append({"op": "set_shot", "shot": p.shot.id, "gain": SONG_GAIN})
    return out


# How a vlog joins its pictures (2026-12-11, sarah: "I don't like these
# transitions", after Cozy's whip swipes, whooshes and beat push-ins). Read
# from the 104 pro vlogs in taste/descriptions: 5556 of 5840 joins are plain
# or jump cuts (median video: 98% cuts), the only blends are dissolves (260,
# median 0.79 s) and a few dips to black; not one swipe, flash or zoom.
# So a vlog cuts, and fades only where the day jumps ahead.
SOFT_GAP_H = 3.0     # a jump in the day this long (or a new day) earns a fade [prior]
SOFT_MAX = 2         # about what a pro vlog has (260 dissolves / 104 vlogs)
SOFT_S = 0.8         # the pros' median dissolve


def soft_joins(plan: sel.Plan) -> list[dict]:
    """set_transition ops: a slow fade into a scene that starts hours after
    the last one ended (or on another day), at most SOFT_MAX, the biggest
    jumps first; every other join stays a cut."""
    scenes = [s for s in plan.sessions if s]
    jumps = []
    for a, b in zip(scenes, scenes[1:]):
        x, y = a[-1].shot.when, b[0].shot.when
        if not (x and y):
            continue
        gap_h = (y - x).total_seconds() / 3600
        if gap_h >= SOFT_GAP_H or y.date() != x.date():
            jumps.append((gap_h, a[-1].shot.id))
    jumps.sort(reverse=True)
    return [{"op": "set_transition", "shot": k, "kind": "dissolve", "dur": SOFT_S}
            for _, k in jumps[:SOFT_MAX]]


def carries(plan: sel.Plan) -> list[dict]:
    """set_join ops: inside a scene the place's sound runs on under the next
    shot (an L cut); a scene change keeps the board's default."""
    out = []
    for sess in plan.sessions:
        for p in sess[:-1]:
            out.append({"op": "set_join", "shot": p.shot.id, "sound": "carry_out"})
    return out


# --------------------------------------------------------------------------
# 8. then judge it: one word per scene -- keep, cut, longer
# --------------------------------------------------------------------------

WORDS = ("keep", "cut", "longer")
LONGER = 0.35            # "longer" holds each shot this much more, where it has footage
LONGER_MAX_S = 2.0


def verdict_ops(board: dict, cat, beat_id: str, word: str) -> tuple[list[dict], str, dict]:
    """(ops, the turn's text, the record) for one scene's word. keep = no
    ops; cut = every shot of the scene out; longer = each shot's out point
    later, where its clip has footage. The record carries what the scene
    was (its labels, holds), so a verdict can later be read against the
    picker's reasons (the calibration record), and habits.py reads cut /
    longer as removed / held."""
    if word not in WORDS:
        raise ValueError(f"a scene's word is one of {', '.join(WORDS)}")
    beat = next((b for b in board.get("beats", []) if b.get("id") == beat_id), None)
    if beat is None:
        raise ValueError("no such scene")
    shots = [e for e in beat.get("shots", []) if not e.get("gap")]
    labels: dict[str, float] = {}
    for e in shots:
        s = cat.shots.get(str(e["id"]).split("~")[0]) if cat else None
        for k, v in (getattr(s, "labels", None) or {}).items():
            labels[k] = max(labels.get(k, 0.0), float(v))
    rec = {"kind": "scene_verdict", "beat": beat_id, "title": beat.get("title", ""), "word": word,
           "shots": len(shots), "seconds": round(sum(float(e["end"]) - float(e["start"]) for e in shots), 2),
           "labels": [k for k, _ in sorted(labels.items(), key=lambda kv: -kv[1])[:5]]}
    title = beat.get("title") or "this"
    if word == "keep":
        return [], f"Kept the {title} scene", rec
    if word == "cut":
        ops = [{"op": "drop_shot", "shot": e.get("key") or e["id"]} for e in shots]
        return ops, f"Cut the {title} scene", rec
    ops = []
    for e in shots:
        s = cat.shots.get(str(e["id"]).split("~")[0]) if cat else None
        src_end = float(getattr(s, "end", e["end"])) if s is not None else float(e["end"])
        more = min(LONGER_MAX_S, LONGER * (float(e["end"]) - float(e["start"])))
        to = min(src_end, float(e["end"]) + more)
        if to > float(e["end"]) + 0.1:
            ops.append({"op": "trim", "shot": e.get("key") or e["id"], "edge": "out", "to": round(to, 3)})
    return ops, f"Held the {title} scene longer", rec
