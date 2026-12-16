"""The director with no model: a cut plan written by rules, in a creator's style.

Why this exists (the brief of 2026-12-14). cutplan.py made the edit one
inspectable document, and a model can write it -- but the AI switch is off
by default and costs money, so almost every Make still ran the old path:
one window per clip around its busiest second, in the day's order, music at
one level. That is the "Apple Memories" cut.

This writes the same document from what the Mac already read
(reading.moments: sentences with their breath, laughs with what led to
them, actions from start to settle, held views), free and on this Mac, so
the directed path is the one a beta user gets. The plan goes through the
same `cutplan.check` and `cutplan.ops` as a model's, so nothing here can
show seconds that were not filmed.

A *direction* is a conditional strategy, not a preset of effects:

    personality   keeps what she says and the laughs; opens cold on a line;
                  b-roll only as cutaways; music steps out under her
    cinematic     held views and motion, the place's own sound, music in
                  late, a fade only where the day jumps, ends on stillness
    dayreel       opens on movement with the song, quick progression
                  through the day's stops, one line per stop
    chaotic       the punchline first, hard cuts, the laugh held on a
                  frozen frame, the music dropped out under talk
    minimal       quiet details and views, natural sound, almost no words

Everything is decided from the footage: a punch-in only on a jump cut
inside one piece of talk, a freeze only after a laugh, a burst of quick
shots only where a stop has the movement for it, a fade only across a real
gap of hours. Nothing happens at a fixed interval.

References (make.fingerprint's `fp`, when reels or a vibe were given) bend
the direction instead of replacing it: their shot length sets the b-roll's,
a wordless reel takes the words off, their opening sets how long ours runs.
Reference research (knowledge.py: an injected provider, a knowledge file,
else what the founder's reference videos measured) is taken as
recommendations for each direction's numbers; with none, the priors below
stand.

Every number is a prior. `tests/test_direct.py`.
"""

from __future__ import annotations

import math

from . import brief, cutplan, knowledge, reading, select as sel, storyboard as sb

AUTO = "auto"
PREFIX = "dir:"                  # how a direction travels in the Make request's `trend`

# weights: what a moment of each kind is worth to this direction (x the clip's own worth)
STYLES: dict[str, dict] = {
    "personality": {
        "name": "Personality vlog", "line": "What you say and the laughs lead; the music steps out under you.",
        "w": {"talk": 1.0, "laugh": 1.25, "action": 0.35, "hold": 0.25, "whole": 0.3}, "overheard": 0.55,
        "broll": (1.2, 2.4), "talk_max": 9.0, "talk_share": 0.65, "per_clip_talk": 3,
        "open": "talk", "end": "talk", "music_gain": 0.4, "music_from": "after_open", "glimpses": 5,
        "words": "said", "words_per_scene": 2, "burst": False, "fade_gap_h": None, "ambience": False,
        "punch_jump": 0.12, "freeze_laugh": 0.0, "long_s": 150.0},
    "cinematic": {
        "name": "Cinematic diary", "line": "Held views and movement, the place's own sound, music in late.",
        "w": {"talk": 0.3, "laugh": 0.5, "action": 0.75, "hold": 1.0, "whole": 0.5}, "overheard": 0.3,
        "broll": (2.2, 4.5), "talk_max": 6.0, "talk_share": 0.2, "per_clip_talk": 1,
        "open": "hold", "end": "hold", "music_gain": 0.42, "music_from": "after_open",
        "words": "none", "words_per_scene": 0, "burst": False, "fade_gap_h": 3.0, "ambience": True,
        "punch_jump": 0.0, "freeze_laugh": 0.0, "long_s": 120.0},
    "dayreel": {
        "name": "Day in my life reel", "line": "Opens on movement with the song; the day, stop by stop, fast.",
        "w": {"talk": 0.6, "laugh": 0.85, "action": 1.0, "hold": 0.45, "whole": 0.55}, "overheard": 0.4,
        "broll": (0.7, 1.5), "talk_max": 4.0, "talk_share": 0.3, "per_clip_talk": 1,
        "open": "action", "end": "any", "music_gain": 0.6, "music_from": "start",
        "words": "scene", "words_per_scene": 1, "burst": True, "fade_gap_h": None, "ambience": False,
        "punch_jump": 0.0, "freeze_laugh": 0.0, "long_s": 45.0},
    "chaotic": {
        "name": "Chaotic Gen Z vlog", "line": "The punchline first, hard cuts, the laugh held on a frozen frame.",
        "w": {"talk": 0.95, "laugh": 1.45, "action": 0.8, "hold": 0.15, "whole": 0.35}, "overheard": 0.8,
        "broll": (0.5, 1.0), "talk_max": 5.0, "talk_share": 0.6, "per_clip_talk": 3,
        "open": "punchline", "end": "laugh", "music_gain": 0.6, "music_from": "after_open",
        "words": "said", "words_per_scene": 3, "burst": True, "fade_gap_h": None, "ambience": False,
        "punch_jump": 0.18, "freeze_laugh": 0.6, "music_out_on_talk": True, "long_s": 60.0},
    "minimal": {
        "name": "Minimal lifestyle", "line": "Quiet details and views, natural sound, almost no words.",
        "w": {"talk": 0.1, "laugh": 0.3, "action": 0.45, "hold": 1.0, "whole": 0.6}, "overheard": 0.1,
        "broll": (2.5, 4.0), "talk_max": 4.0, "talk_share": 0.08, "per_clip_talk": 1,
        "open": "hold", "end": "hold", "music_gain": 0.22, "music_from": "after_open",
        "words": "none", "words_per_scene": 0, "burst": False, "fade_gap_h": None, "ambience": True,
        "punch_jump": 0.0, "freeze_laugh": 0.0, "long_s": 90.0},
}

SAID_WORDS = (2, 7)          # a spoken line short enough to stand on screen as she said it
OPEN_TALK_S = (1.0, 5.5)     # a cold open on a line: long enough to land, short enough to hook
MIN_BROLL_S = 0.5
AMBIENT_DB = -38.0           # a quiet shot with this much sound of its own is worth hearing
FINISH_S = 2.5               # a sentence is let finish when that takes no more than this
END_MIN_S = 1.5              # the last shot stays at least this long, where it was filmed: a video ends, it doesn't stop
GLIMPSE_S = 0.55             # one glimpse in an opening run (the founder's references: 8-10 shots in the first 5 s)
GLIMPSE_STOPS = 3            # ...which needs this many stops to glimpse, or it is just the first scene twice
BURST_MIN = 3                # a run of quick shots needs this many moving moments at one stop
HELD_AFTER_BURST = 1.7       # ...and is answered by one shot held this many b-roll lengths
SCENES_MAX = 7


def names() -> list[dict]:
    """The directions as the Make popup lists them (beside trendy.names)."""
    return ([{"id": PREFIX + AUTO, "name": "Directed for you", "line": "VibeCut reads what was said and done in the footage and picks the direction."}]
            + [{"id": PREFIX + k, "name": v["name"], "line": v["line"]} for k, v in STYLES.items()])


def style_of(trend: str | None) -> str | None:
    """`dir:personality` -> "personality"; None for anything else."""
    if isinstance(trend, str) and trend.startswith(PREFIX) and (trend[len(PREFIX):] in STYLES or trend[len(PREFIX):] == AUTO):
        return trend[len(PREFIX):]
    return None


def strategy(style: str, fp: dict | None = None, query: dict | None = None) -> dict:
    """The direction's numbers for this Make: the priors, then what the
    reference knowledge recommends for it (knowledge.py: an injected
    provider, a knowledge file, else what the reference videos measured;
    nothing when none is there), then bent by this Make's own references (a
    reel or vibe the creator chose)."""
    st = dict(STYLES[style])
    st["id"] = style
    g = knowledge.guidance({"direction": style, **(query or {})})
    if g:
        pc, au, ty = g.get("pacing") or {}, g.get("audio") or {}, g.get("typography") or {}
        if pc.get("broll_s"):
            st["broll"] = tuple(pc["broll_s"])
        for k_from, k_to in (("talk_max_s", "talk_max"), ("talk_share", "talk_share"), ("opening_s", "opening_s")):
            if k_from in pc:
                st[k_to] = pc[k_from]
        for k in ("music_gain", "music_from", "music_out_on_talk", "ambience"):
            if k in au:
                st[k] = au[k]
        for k in ("words", "words_per_scene"):
            if k in ty:
                st[k] = ty[k]
        st["knowledge"] = {"source": g.get("source"), "used": sorted(k for k in ("pacing", "audio", "typography") if g.get(k)),
                           "text": knowledge.as_text(g)}
    if fp and fp.get("refs_used"):
        med = fp.get("median_s")
        if med:
            lo, hi = st["broll"]
            mid = max(0.5, min(6.0, float(med)))
            st["broll"] = (round(max(MIN_BROLL_S, mid * lo / ((lo + hi) / 2)), 2), round(mid * hi / ((lo + hi) / 2), 2))
        if (fp.get("text") or {}).get("share", 1.0) < 0.05:
            st["words"], st["words_per_scene"] = "none", 0
        st["bent_by_reference"] = True
    return st


def brief_for(style: str, fp: dict | None = None, query: dict | None = None) -> str:
    """The direction as words for a model that directs (cutplan.ask): the
    same strategy, as an editor would be briefed, with the reference
    research's recommendations when a provider has any."""
    st = strategy(style, fp, query)
    w = st["w"]
    lead = sorted(w, key=lambda k: -w[k])[:2]
    return (f"Direction: {st['name']}. {st['line']} Lean on {lead[0]} and {lead[1]} moments. "
            f"B-roll about {st['broll'][0]:.1f}-{st['broll'][1]:.1f} s; talk at most about {100 * st['talk_share']:.0f}% of the video. "
            + {"talk": "Open cold on something she says.", "hold": "Open on a held view with the place's own sound.",
               "action": "Open on movement already under way, with the song.", "punchline": "Open on the funniest second."}[st["open"]]
            + (" Use a punch-in only on a jump cut inside one piece of talk." if st["punch_jump"] else " No push-ins.")
            + (" A laugh may end on a short frozen frame." if st["freeze_laugh"] else "")
            + (" Almost no words on screen." if st["words"] == "none" else "")
            + ("\n\n" + st["knowledge"]["text"] if (st.get("knowledge") or {}).get("text") else ""))


# --------------------------------------------------------------------------
# moments, read for a direction
# --------------------------------------------------------------------------

def _rows(rec: dict, a: float, b: float) -> list[dict]:
    return [r for r in reading.track(rec) if a - 0.5 <= r["t"] <= b]


def candidates(clips: dict[str, dict], cut=None, listen: bool = True) -> list[dict]:
    """Every moment of every usable clip with what a direction scores it by:
    {clip, name, t0, t1, kind, said, words, lens, face, motion, laugh, loud,
    sharp, worth, when, shot}."""
    rejected = cut[0] if cut else set()
    shots = sb.shots_from_clips(list(clips.values()), cut)
    best: dict[str, sb.Shot] = {}
    for s in shots:
        if s.clip_id not in best or (s.worth or s.score) > (best[s.clip_id].worth or best[s.clip_id].score):
            best[s.clip_id] = s
    out = []
    for rec in sorted((c for c in clips.values() if c["id"] not in rejected),
                      key=lambda c: (c.get("capture_time") or "9999", c.get("name") or "")):
        shot = best.get(rec["id"])
        if shot is None:
            continue
        evs = reading.events(rec, listen=listen)
        lv = reading.level(rec) if listen else []
        for m in reading.moments(rec, listen=listen):
            rows = _rows(rec, m["t0"], m["t1"])
            n = max(1, len(rows))
            said = " ".join(e["text"] for e in evs if e["kind"] == "says" and e["text"] and e["t0"] >= m["t0"] - 0.4 and e["t1"] <= m["t1"] + 0.4)
            seg = lv[int(m["t0"] * reading.LEVEL_HZ):int(math.ceil(m["t1"] * reading.LEVEL_HZ))] if len(lv) else []
            out.append({**m, "said": said, "words": len(said.split()),
                        "lens": sum(1 for r in rows if r["lens"]) / n, "face": max((r["face"] for r in rows), default=0.0),
                        "motion": sum(r["motion"] for r in rows) / n,
                        "laugh": any(e["kind"] == "laughs" and e["t0"] < m["t1"] and e["t1"] > m["t0"] for e in evs),
                        "loud": float(sorted(seg)[len(seg) // 2]) if len(seg) else -90.0,
                        "sharp": any(e["kind"] == "sound" and m["t0"] <= e["t0"] <= m["t1"] for e in evs),
                        # someone is talking through a moment that is not a piece of talk: not a quiet view
                        "voiced": m["kind"] not in ("talk", "laugh") and sum(
                            max(0.0, min(m["t1"], e["t1"]) - max(m["t0"], e["t0"])) for e in evs if e["kind"] == "says")
                            >= 0.3 * (m["t1"] - m["t0"]),
                        "speech": [(e["t0"], e["t1"]) for e in evs if e["kind"] == "says" and e["t1"] > m["t0"] and e["t0"] < m["t1"]],
                        "clip_s": float(rec.get("duration") or 0.0),
                        "worth": float(shot.worth if shot.worth is not None else shot.score), "when": shot.when, "shot": shot,
                        "photo": bool(rec.get("photo"))})
    return out


def pick_style(cands: list[dict], fmt: str) -> tuple[str, str]:
    """The direction the footage itself suggests, and why (for "auto")."""
    # words that were heard and read, to the lens or not: a day full of talk is a personality's, whoever it is said to
    talk = [c for c in cands if c["kind"] == "talk" and c["words"] >= 4]
    laughs = [c for c in cands if c["kind"] == "laugh"]
    clips = len({c["clip"] for c in cands}) or 1
    said = len({c["clip"] for c in talk})
    if fmt == "short":
        if len(laughs) >= 2 and said >= 3:
            return "chaotic", f"{len(laughs)} laughs and {said} clips with talk"
        return "dayreel", "a short: the day told fast"
    if said >= 4 or said / clips >= 0.25:
        return "personality", f"someone talks in {said} of {clips} clips"
    holds = sum(1 for c in cands if c["kind"] == "hold")
    moves = sum(1 for c in cands if c["kind"] == "action")
    if said == 0 and holds >= moves:
        return "minimal", "nobody talks and most of it is held views"
    return "cinematic", "mostly views and movement, little said"


def _score(c: dict, st: dict) -> float:
    w = st["w"].get(c["kind"], 0.3)
    if c["kind"] == "talk":
        if c["lens"] < 0.3:
            w *= st["overheard"]          # talk not said to the audience is chatter (trim.addressed)
        if c["words"] and c["words"] < 3:
            w *= 0.6
    if c["kind"] in ("hold", "whole") and c["face"] >= 0.3 and not c["said"]:
        w *= 0.7                          # a face with nothing said (worth.py takes a little off, too)
    if c.get("voiced"):
        w *= 0.3                          # the middle of someone's sentence is neither a view nor a line
    return w * (0.35 + c["worth"])


def _length(c: dict, st: dict) -> tuple[float, float]:
    """The source seconds of a moment this direction shows: talk and laughs
    whole; an action from its start for as long as it earns; a held view's
    middle, longer the stiller it is."""
    a, b = c["t0"], c["t1"]
    if c["kind"] in ("talk", "laugh"):
        # never leave in the middle of a sentence: one that starts inside the moment and runs past
        # its end is finished if that is close (FINISH_S), else the moment ends before it begins
        for x, y in sorted(c.get("speech") or []):
            if a <= x < b and y > b + 0.15:
                if x - 0.1 - a >= cutplan.MIN_SHOT_S + 0.3 and (b - x < 0.6 or y - b > FINISH_S):
                    b = x - 0.1                       # it had barely begun (or runs long): leave before it
                elif y - b <= FINISH_S:
                    b = min(c.get("clip_s", y + 0.2), y + 0.2)
            if x < a and a + 0.1 < y < b:             # ...and never arrive in the middle of one
                if y - a < 0.6 or a - x > FINISH_S:
                    a = min(b - cutplan.MIN_SHOT_S, y + 0.1)   # only its tail: start after it
                else:
                    a = max(0.0, x - 0.2)
        return a, b
    # a shot with no talk never clips a sentence: it is cut from the longest stretch of the moment nobody speaks in
    free, t = [], a
    for x, y in sorted(c.get("speech") or []):
        if x - 0.15 > t:
            free.append((t, x - 0.15))
        t = max(t, y + 0.15)
    if t < b:
        free.append((t, b))
    if c.get("speech"):
        if not free:
            return a, a
        a, b = max(free, key=lambda r: r[1] - r[0])
    lo, hi = st["broll"]
    still = 1.0 - max(0.0, min(1.0, c["motion"] / 45.0))
    # long because something is in it, short because one look is enough: the stiller and the
    # stronger the moment (its rank among this shoot's moments), the longer it stays
    want = (lo + (hi - lo) * still) * (0.7 + 0.75 * float(c.get("rank", 0.5)))
    if c.get("photo"):
        want = min(want, 2.5)
    want = max(MIN_BROLL_S, min(want, b - a))
    if c["kind"] == "action":
        return a, a + want                # start an action as it begins
    mid = (a + b) / 2
    return max(a, mid - want / 2), min(b, mid + want / 2)


def _overlaps(c: dict, taken: list[dict]) -> bool:
    return any(t["clip"] == c["clip"] and min(c["b"], t["b"]) - max(c["a"], t["a"]) > cutplan.SHARED_S for t in taken)


def _stops(cands: list[dict]) -> list[list[dict]]:
    """Candidates grouped by the stop of the day they were filmed at
    (brief.spots), in the day's order, folded to at most SCENES_MAX."""
    shots = list({c["shot"].id: c["shot"] for c in cands}.values())
    stop = brief.spots(shots)
    groups: dict[int, list[dict]] = {}
    for c in cands:
        groups.setdefault(stop.get(c["shot"].id, 0), []).append(c)
    out = [groups[k] for k in sorted(groups)]
    while len(out) > SCENES_MAX:          # the thinnest stop joins the one before it (or after, for the first)
        k = min(range(len(out)), key=lambda i: len({c["clip"] for c in out[i]}))
        j = k - 1 if k > 0 else 1
        out[min(j, k)] = out[min(j, k)] + out[max(j, k)]
        del out[max(j, k)]
    return out


def _scene_name(group: list[dict]) -> tuple[str, bool]:
    from . import daylog
    for c in sorted(group, key=lambda x: -x["worth"]):
        for p in daylog.phrases(c["shot"].labels):
            return p, True
    when = next((c["when"] for c in group if c["when"]), None)
    return (sb.part_of_day(when) if when else "part"), False


# --------------------------------------------------------------------------
# the plan
# --------------------------------------------------------------------------

def write(clips: dict[str, dict], cut=None, fmt: str = "tall", seconds: float = 60.0, style: str = AUTO,
          fp: dict | None = None, about: str = "", told: dict | None = None, listen: bool = True) -> dict:
    """A cut plan for this footage in `style` (cutplan.SCHEMA's shape, plus
    each shot's `punch` / `hold` and the music's `gain`), ready for
    cutplan.check. Raises cutplan.PlanError when nothing can be shown."""
    cands = candidates(clips, cut, listen)
    if not cands:
        raise cutplan.PlanError("none of the clips had a moment to show")
    why_style = ""
    if style == AUTO or style not in STYLES:
        style, why_style = pick_style(cands, fmt)
    st = strategy(style, fp, {"format": fmt, "seconds": seconds, "footage": {
        "clips": len({c["clip"] for c in cands}), "laughs": sum(1 for c in cands if c["kind"] == "laugh"),
        "talk_clips": len({c["clip"] for c in cands if c["kind"] == "talk" and c["lens"] >= 0.3})}})
    told = told or {}
    boost = told.get("boost") if isinstance(told.get("boost"), dict) else {}     # the Director's talk: shot id -> weight
    order = sorted(cands, key=lambda c: c["worth"])
    for k, c in enumerate(order):
        c["rank"] = k / max(1, len(order) - 1)
    for c in cands:
        c["a"], c["b"] = _length(c, st)
        c["len"] = c["b"] - c["a"]
        c["score"] = _score(c, st) + float(boost.get(c["shot"].id, 0.0))
    cands = [c for c in cands if c["len"] >= MIN_BROLL_S and not (c["kind"] == "talk" and c["len"] > st["talk_max"])
             and not c["voiced"]]     # the middle of a sentence is offered as that sentence, never as a "view"
    target = max(12.0, min(float(seconds or st["long_s"]), st["long_s"] if fmt == "short" or style in ("dayreel", "chaotic") else float(seconds or 90.0)))

    # ---- the opening: one moment from anywhere in the day that this direction opens on
    def opener() -> dict | None:
        pool: list[dict] = []
        if st["open"] in ("talk", "punchline"):
            pool = [c for c in cands if c["kind"] == "talk" and c["lens"] >= 0.3 and c["words"] >= 3
                    and OPEN_TALK_S[0] <= c["len"] <= OPEN_TALK_S[1]]
            if st["open"] == "punchline":
                pool = [c for c in cands if c["kind"] == "laugh" and c["len"] <= 5.0] or pool
            pool = pool or [c for c in cands if c["kind"] == "laugh"]
        if st["open"] == "hold":
            # an establishing view: from the earliest stop that has one, so the day still starts where it started
            pool = [c for c in cands if c["kind"] == "hold" and c["face"] < 0.2 and not c["voiced"]]
            if pool:
                first = min(c["when"].timestamp() if c["when"] else 0.0 for c in pool)
                pool = [c for c in pool if (c["when"].timestamp() if c["when"] else 0.0) <= first + brief.SPOT_GAP_S]
        if not pool:
            pool = [c for c in cands if c["kind"] == "action"] or cands
            return max(pool, key=lambda c: (c["motion"] if st["open"] == "action" else 0.0) / 60.0 + c["score"])
        return max(pool, key=lambda c: c["score"] + (0.15 if c["laugh"] else 0.0))

    op = opener()
    if op is not None and st["open"] == "action":
        hook = float((fp or {}).get("hook_s") or st.get("opening_s") or 1.5)
        op["b"] = min(op["b"], op["a"] + max(1.0, min(3.0, hook)))
        op["len"] = op["b"] - op["a"]
    taken: list[dict] = [op] if op else []
    used_s = op["len"] if op else 0.0

    # ---- each stop gets time by what happened there, then its best moments that don't repeat
    stops = _stops(cands)
    weight = [math.sqrt(sum(sorted((c["score"] for c in g), reverse=True)[:5])) for g in stops]
    total_w = sum(weight) or 1.0
    scenes: list[dict] = []
    talk_s = op["len"] if op and op["kind"] in ("talk", "laugh") else 0.0
    for g, w in zip(stops, weight):
        quota = (target - (op["len"] if op else 0.0)) * w / total_w
        picked: list[dict] = []
        per_clip: dict[str, int] = {}
        got = 0.0
        for c in sorted(g, key=lambda c: -c["score"]):
            if got >= quota or (got + c["len"] > quota * 1.35 and picked):
                continue
            is_talk = c["kind"] in ("talk", "laugh")
            cap = st["per_clip_talk"] if is_talk else 1
            if per_clip.get(c["clip"], 0) >= max(cap, 1) or _overlaps(c, taken + picked):
                continue
            if is_talk and talk_s + c["len"] > st["talk_share"] * target and c["kind"] != "laugh":
                continue
            if not is_talk and any(sel.same_view(c["shot"], p["shot"]) for p in picked + taken if p["kind"] not in ("talk", "laugh")):
                continue                  # the same view twice reads as a slideshow repeating itself
            picked.append(c)
            per_clip[c["clip"]] = per_clip.get(c["clip"], 0) + 1
            got += c["len"]
            talk_s += c["len"] if is_talk else 0.0
        if picked:
            picked.sort(key=lambda c: (c["when"].timestamp() if c["when"] else 0.0, c["name"] or "", c["a"]))
            scenes.append({"group": g, "shots": _cutaways(picked)})
            taken += picked
            used_s += got

    if not scenes and op is None:
        raise cutplan.PlanError("nothing in the footage fits this direction")

    # ---- a run of glimpses before her line (what two of the founder's three references open on:
    # quick shots of what's coming with the song, then the music steps out and she talks). Only
    # when the day has stops enough to glimpse, from seconds the video does not show again.
    glimpses: list[dict] = []
    if st.get("glimpses") and op is not None and op["kind"] in ("talk", "laugh") and len(stops) >= GLIMPSE_STOPS:
        for g in stops:
            spare = [c for c in g if c["kind"] in ("action", "hold", "whole") and c["len"] >= GLIMPSE_S + 0.1
                     and not _overlaps(c, taken + glimpses)
                     and not any(sel.same_view(c["shot"], t["shot"]) for t in glimpses)]
            if spare:
                c = dict(max(spare, key=lambda c: c["score"] + c["motion"] / 120.0))
                c["b"] = c["a"] + GLIMPSE_S
                c["len"] = GLIMPSE_S
                glimpses.append(c)
        glimpses = glimpses[:st["glimpses"]] if len(glimpses) >= GLIMPSE_STOPS else []

    # ---- rhythm from the footage: where a stop has the movement for it, a run of quick shots
    # answered by one held; never at an interval
    if st["burst"]:
        for sc in scenes:
            quick = [c for c in sc["shots"] if c["kind"] == "action" and c["motion"] >= reading.MOVING]
            held = [c for c in sc["shots"] if c["kind"] in ("hold", "whole")]
            if len(quick) >= BURST_MIN and held:
                h = max(held, key=lambda c: c["score"])
                room = h["t1"] - h["a"]
                h["b"] = h["a"] + min(room, max(h["len"], st["broll"][1] * HELD_AFTER_BURST))
                h["len"] = h["b"] - h["a"]
                h["why_long"] = "held after a run of quick shots"
                sc["shots"] = [c for c in sc["shots"] if c is not h] + [h]

    # ---- the ending: what this direction closes on, from the last stop
    if scenes:
        last = scenes[-1]["shots"]
        end = None
        if st["end"] == "talk":
            end = next((c for c in reversed(last) if c["kind"] == "talk" and c["lens"] >= 0.3), None)
        elif st["end"] == "laugh":
            end = next((c for c in reversed(last) if c["laugh"]), None)
        elif st["end"] == "hold":
            holds = [c for c in last if c["kind"] in ("hold", "whole") and not c["said"]]
            end = min(holds, key=lambda c: c["motion"]) if holds else None
            if end is not None:           # the quietest picture, held as long as it was filmed still
                end["b"] = min(end["t1"], end["a"] + max(end["len"], st["broll"][1] * 1.5))
                end["len"] = end["b"] - end["a"]
        if end is not None:
            last.remove(end)
            last.append(end)
            end["ending"] = True
        fin = last[-1]
        if fin["len"] < END_MIN_S and fin["kind"] not in ("talk", "laugh"):
            fin["b"] = min(fin["t1"], fin["a"] + END_MIN_S)
            fin["len"] = fin["b"] - fin["a"]

    # ---- the document
    out_scenes: list[dict] = []
    n = 0
    shots_flat: list[tuple[dict, dict]] = []

    def shot_of(c: dict, purpose: str) -> dict:
        heard = c["kind"] in ("talk", "laugh")
        ambient = st["ambience"] and not heard and not c["voiced"] and (c["sharp"] or c["loud"] >= AMBIENT_DB) \
            and c["kind"] in ("hold", "whole", "action")
        return {"clip": c["clip"], "in": round(c["a"], 2), "out": round(c["b"], 2), "purpose": purpose,
                "sound": "keep" if heard or (ambient and c["sharp"]) else "under", "join": "cut", "text": "",
                "free": not heard, "punch": 0.0, "hold": 0.0}

    def why(c: dict) -> str:
        if c["kind"] == "talk":
            return ("she says it to the camera" if c["lens"] >= 0.3 else "something said here") + (", whole" if c["words"] else "")
        if c["kind"] == "laugh":
            return "the laugh, with what led to it"
        if c.get("why_long"):
            return c["why_long"]
        if c.get("ending"):
            return "the quietest picture, to end on"
        if c["kind"] == "action":
            return "movement, from where it starts"
        return "a held view" + (" with its own sound" if c["sharp"] else "")

    if op is not None:
        s = shot_of(op, {"talk": "cold open: a line of hers before anything else", "punchline": "cold open: the funniest second",
                         "hold": "opens on the place, in its own sound", "action": "opens on movement already under way"}[st["open"]])
        if st["open"] == "hold":
            s["sound"] = "keep"           # the place is heard before the music arrives
        rows = []
        for c in glimpses:
            gs = shot_of(c, "a glimpse of what's coming")
            gs["sound"] = "mute"
            n += 1
            rows.append(gs)
            shots_flat.append((gs, c))
        n += 1
        shots_flat.append((s, op))
        if glimpses:
            s["purpose"] = "then her line, with the music out of the way"
        out_scenes.append({"name": "Cold open" if st["open"] in ("talk", "punchline") else "Opening",
                           "purpose": ("glimpses of the day with the song, then a line of hers" if glimpses
                                       else "a reason to keep watching, from this day"), "shots": rows + [s]})
    for sc in scenes:
        name, named = _scene_name(sc["group"])
        rows = []
        for c in sc["shots"]:
            s = shot_of(c, why(c))
            n += 1
            rows.append(s)
            shots_flat.append((s, c))
        out_scenes.append({"name": name[:1].upper() + name[1:], "purpose": _purpose(sc["shots"]), "shots": rows, "_named": named})

    _dress(out_scenes, shots_flat, st)
    for sc in out_scenes:
        sc.pop("_named", None)

    first_scene_shot = (len(glimpses) + 2) if op is not None and len(shots_flat) > len(glimpses) + 1 else 1
    late = st["music_from"] == "after_open" and op is not None and len(shots_flat) > 1 and not glimpses
    out_for = [k for k, (s, c) in enumerate(shots_flat, 1) if st.get("music_out_on_talk") and s["sound"] == "keep" and k >= first_scene_shot
               and (c["laugh"] or s["hold"])]      # the song drops out for the punchline, not for every sentence
    alt = {"personality": "cinematic", "cinematic": "minimal", "dayreel": "personality", "chaotic": "dayreel", "minimal": "cinematic"}[style]
    return {
        "understanding": _understanding(cands, stops),
        "concepts": [{"name": st["name"], "idea": st["line"], "opening": STR_OPEN[st["open"]], "ending": STR_END[st["end"]]},
                     {"name": STYLES[alt]["name"], "idea": STYLES[alt]["line"], "opening": STR_OPEN[STYLES[alt]["open"]],
                      "ending": STR_END[STYLES[alt]["end"]]}],
        "chosen": st["name"],
        "why_chosen": (why_style[:1].upper() + why_style[1:] + "." if why_style else "The direction you picked.")
                      + (" Bent by your reference: its shot length" + (" and no words." if st["words"] == "none" else ".") if st.get("bent_by_reference") else "")
                      + (f" Reference research used for {', '.join(st['knowledge']['used'])}." if (st.get("knowledge") or {}).get("used") else ""),
        "title": "", "scenes": out_scenes, "direction": style,
        "music": {"feel": {"personality": "light, out of the way", "cinematic": "slow, spacious", "dayreel": "upbeat, on the beat",
                           "chaotic": "loud, stop-start", "minimal": "barely there"}[style],
                  "starts_at_shot": first_scene_shot if late else 1, "out_for_shots": out_for,
                  # with glimpses the song opens the video; otherwise its drop lands where the day starts
                  "drop_at_shot": (0 if glimpses else first_scene_shot) if len(shots_flat) > 1 else 0, "gain": st["music_gain"]},
    }


STR_OPEN = {"talk": "cold, on a line she says to the camera", "hold": "on a held view in the place's own sound",
            "action": "on movement already under way, with the song", "punchline": "on the funniest second of the day"}
STR_END = {"talk": "on her last words to the camera", "hold": "on the quietest picture, held", "any": "on the day's last stop",
           "laugh": "on a laugh, abruptly"}


def _cutaways(picked: list[dict]) -> list[dict]:
    """Talk never runs into talk from another clip while the stop has a
    cutaway to put between (two pieces of one clip may touch: a jump cut)."""
    out = list(picked)
    i = 1
    while i < len(out):
        a, b = out[i - 1], out[i]
        if a["kind"] in ("talk", "laugh") and b["kind"] in ("talk", "laugh") and a["clip"] != b["clip"]:
            j = next((k for k in range(i + 1, len(out)) if out[k]["kind"] not in ("talk", "laugh")), None)
            if j is not None:
                out.insert(i, out.pop(j))
                i += 1
        i += 1
    return out


def _purpose(shots: list[dict]) -> str:
    t = sum(1 for c in shots if c["kind"] in ("talk", "laugh"))
    if t and t >= len(shots) / 2:
        return "what she says here, with what she was looking at"
    if any(c["laugh"] for c in shots):
        return "the stop, and the laugh in it"
    return "what this stop looked like, in the order it happened"


def _understanding(cands: list[dict], stops: list[list[dict]]) -> str:
    clips = len({c["clip"] for c in cands})
    talk = len({c["clip"] for c in cands if c["kind"] == "talk" and c["lens"] >= 0.3})
    laughs = sum(1 for c in cands if c["kind"] == "laugh")
    return (f"{clips} clips over {len(stops)} stops. She talks to the camera in {talk} of them"
            + (f", and there {'are' if laughs != 1 else 'is'} {laughs} laugh{'s' * (laughs != 1)}" if laughs else "")
            + f". Read by rules on this Mac: {len(cands)} moments with their seconds; nothing was sent anywhere.")


def _dress(scenes: list[dict], flat: list[tuple[dict, dict]], st: dict) -> None:
    """Sound across cuts, words, and the few motivated moves, each from what
    the two shots either side of a cut are."""
    for k, (s, c) in enumerate(flat):
        nxt = flat[k + 1] if k + 1 < len(flat) else None
        prev = flat[k - 1] if k > 0 else None
        # her voice runs on over the cutaway that follows it (an L cut), when that cutaway has no voice of its own
        if nxt and s["sound"] == "keep" and c["kind"] == "talk" and nxt[0]["sound"] == "under" and not s["hold"]:
            s["join"] = "sound_runs_on"
        # a fade only where the day really jumps
        if nxt and st["fade_gap_h"] and c["when"] and nxt[1]["when"] and \
                abs((nxt[1]["when"] - c["when"]).total_seconds()) >= st["fade_gap_h"] * 3600 and k > 0:
            s["join"] = "fade"
        # a punch-in only on a jump cut: the next piece of the same talk
        if prev and st["punch_jump"] and c["kind"] == "talk" and prev[1]["kind"] == "talk" and prev[1]["clip"] == c["clip"] \
                and c["face"] >= 0.12 and not prev[0]["punch"]:
            s["punch"] = st["punch_jump"]
        # the laugh held on its last frame
        if st["freeze_laugh"] and c["laugh"]:
            s["hold"] = st["freeze_laugh"]
    for sc in scenes:
        left = st["words_per_scene"]
        for s in sc["shots"]:
            c = next(cc for ss, cc in flat if ss is s)
            if left <= 0:
                break
            if st["words"] == "said" and c["kind"] == "talk" and SAID_WORDS[0] <= c["words"] <= SAID_WORDS[1] \
                    and len(c["said"]) <= cutplan.MAX_TEXT:
                s["text"] = c["said"].rstrip(".!,").lower()      # her own words, as she said them
                left -= 1
            elif st["words"] == "scene" and sc.get("_named") and s is sc["shots"][0] and s["out"] - s["in"] >= 1.2:
                s["text"] = sc["name"].lower()
                left -= 1
