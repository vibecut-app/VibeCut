"""The technique library: how an admired vlog is cut, as things VibeCut can do.

A learnt reel used to come back as habits in numbers -- shots of 2.5 s, a
dissolve at 15% of joins, a warm look (cutgrammar/style.py). That is what
the reel *looks* like. What a creator points at when she says "like that
one" is also what its editor *did*: let her voice run on over the next
picture, pulled the music out when she talked, put a card where each part
of the day begins, punched in on the line that mattered. Those are
techniques, and an editor names them.

Three things live here.

**The library.** Each technique has a name a person would use, what it is
for, where editors use it, what footage it needs, and -- the part that
keeps the product honest -- whether VibeCut can do it today:

    can      there are editing operations that do it, named here
    near     it does something close; what, is said
    cannot   it can't, and the missing piece is named

`tests/test_techniques.py` holds every `can` against the board's own list
of operations, so the library can't promise an operation that isn't there,
and against a real board, so it can't promise one that changes nothing.

**Where editors use it** is not written by hand. taste/descriptions holds
101 vlogs broken down shot by shot by an experienced editor's eye
(taste/editor.py): each technique with the shots that show it. `contexts()`
reads from them what each technique's shots are -- a talk, a detail, the
opening -- and how they differ from the vlog's other shots.

**Reading a reel.** `read(description)` finds the techniques a video uses
from its shot-by-shot description (taste/describe.py, the same schema for
a reel and for a VibeCut board), each with the seconds it shows at. Rules
only: free, on this Mac. A technique the rules can't see (a split screen,
what a caption is *for*) is "not read", never "not there". `agreement()`
holds the rules against the 101 breakdowns; the numbers are in the
calibration record and every limit is set from them or marked a prior.

**Carrying one over.** `place(technique, board, ...)` finds where in the
creator's own edit the technique belongs -- by what her shots are, not by
the reel's timestamps -- and returns editing operations. Nothing of the
reel is copied: not its order, its words, its pictures or its sound.
"""

from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np

TASTE = Path(__file__).resolve().parents[2] / "taste" / "descriptions"

CAN, NEAR, CANNOT = "can", "near", "cannot"

# ---- limits ---------------------------------------------------------------
# Set against the 101 breakdowns where a rule could be scored (agreement();
# design/research/calibration/2026-11-30-techniques.md); the rest are priors.
TALK = 0.5             # a shot with a voice heard this much of it is talk
ON_FACE = 0.15         # ...and a face this much of the frame is someone on camera
NO_FACE = 0.06         # under this nobody is in the picture
MUSIC_ON = 0.5         # music heard this much of a shot is under it
MUSIC_OFF = 0.5        # ...and under this it is out
JUMP_SHARE = 0.03      # jump cuts are a habit above this share of joins
JUMP_MIN = 2           # ...and at least this many
CUT_SHARE = 0.8        # straight cuts are the style above this share of joins
TEASER_N = 3           # an opening of at least this many quick shots
TEASER_LEN = 1.0       # ...each shorter than the video's usual shot
DROP_MIN_S = 4.0       # music out for at least this long, with music either side
LAUGH = 0.3            # a laugh heard this much of a shot [prior]
# How far each rule agrees with the editors (balanced accuracy over the 101
# vlogs, 2026-11-30; tests/test_techniques.py recomputes it). The limits
# above were set on the same vlogs, so these flatter the rules somewhat.
# A rule at SURE or over is said plainly; between LIKELY and SURE it is
# said as "looks like"; under LIKELY the rule is not used at all.
AGREE = {"jump_cuts": 0.90, "keep_the_laughs": 0.87, "music_drop_out": 0.84, "sound_across_cut": 0.83,
         "straight_cuts": 0.74, "teaser_open": 0.70, "talk_then_show": 0.66}
SURE, LIKELY = 0.8, 0.65
# Tried and dropped, with what they scored: an opening held on one shot
# 0.60, a card of a few large words 0.57, small words under talk as
# subtitles 0.63, long stretches with no music 0.57, a face growing across
# a jump cut as a punch-in 0.51. They wait for a better reading.
TRIED = {"held_open": 0.60, "signpost_cards": 0.57, "subtitles": 0.63, "ambient_soundtrack": 0.57, "punch_in": 0.51}
TALK_OUT = 0.05        # the music under talk when it steps out (vlog.TALK_OUT)
TALK_EASE_S = 0.4      # ...leaving just before the talk and back just after
ROLE_LIFT = 1.5        # a role counts as "where editors use it" at this many times its usual share
MAX_PLACED = 12        # at most this many places per technique in one video


# --------------------------------------------------------------------------
# the library
# --------------------------------------------------------------------------

def _t(name: str, purpose: str, does: str, ops: tuple = (), how: str = "", instead: str = "",
       missing: str = "", needs: str = "", when: str = "edit", group: str = "cut") -> dict:
    return {"name": name, "purpose": purpose, "does": does, "ops": list(ops), "how": how, "instead": instead,
            "missing": missing, "needs": needs, "when": when, "group": group}


# `when`: "edit" = it can be put on an edit that exists (place() below);
# "make" = it is a choice Make takes when it cuts, so it is asked for there.
LIBRARY: dict[str, dict] = {
    # ---- how shots meet -------------------------------------------------
    "straight_cuts": _t("Plain cuts", "Nothing between two shots: the picture just changes. Reads as honest and quick.",
                        CAN, ("set_transition",), "Every cut set to a plain cut."),
    "cut_on_motion": _t("Cuts while something moves", "The cut hides inside a movement, so it isn't felt.",
                        CAN, ("trim",), "Smoother cuts nudges each cut onto movement, never onto a word.", when="make"),
    "jump_cuts": _t("Jump cuts", "Skips the dull seconds inside one shot; the picture hops and the talk stays tight.",
                    NEAR, ("split", "drop_range"), instead="Tighten talk cuts the pauses and stumbles out of someone "
                    "talking to the camera, which leaves jump cuts where they were.",
                    missing="jump cuts through a shot nobody talks in", needs="someone talking to the camera"),
    "whip_or_match_cut": _t("Whip and match cuts", "The move or the shape in one shot carries into the next.",
                            NEAR, ("set_transition",), instead="A swipe between two parts of the day.",
                            missing="finding two shots whose shapes or movements line up"),
    "punch_in": _t("Punch in", "A slow push into the frame on the line that matters.",
                   CAN, ("set_shot",), "A push into the shot while someone talks to the camera.",
                   needs="someone talking to the camera"),
    "speed_ramp": _t("Speed ramp", "A shot rushes, then lands on the beat.",
                     CAN, ("split", "set_shot"), "The end of the opening runs at double speed into the music's drop.",
                     needs="music with a beat", when="make", group="motion"),
    "timelapse": _t("Timelapse", "A long wait shown in a second or two.",
                    CAN, ("set_shot",), "A long still shot played at four times its speed.",
                    needs="a shot of 8 seconds or more with nobody talking", group="motion"),
    "freeze_frame": _t("Freeze frame", "The picture stops on a face or a punchline.",
                       CAN, ("freeze_frame",), "A held frame cut in where someone laughs.",
                       needs="a laugh heard in a shot", group="motion"),
    "split_screen": _t("Split screen", "Two pictures side by side.", CANNOT,
                       missing="more than one picture on screen at a time (the preview and the export draw one)",
                       group="layout"),
    # ---- what is chosen and in what order -------------------------------
    "teaser_open": _t("A teaser to open", "Quick glimpses of what is coming, before the video starts.",
                      CAN, ("choose_option",), "Make opens a vlog on one glimpse from each of up to five later stops.",
                      needs="three or more stops in the day", when="make", group="story"),
    "held_open": _t("One held shot to open", "A single long shot sets the place before anything happens.",
                    CAN, ("trim",), "The first shot held as long as its clip allows.", group="story"),
    "wide_then_close": _t("Wide, then close", "Each place arrives wide and moves in to the detail.",
                          CAN, ("move_shot",), "Make orders each stop wide to medium to close.", when="make", group="story"),
    "hands_and_details": _t("Hands and details", "Close inserts of hands and objects give the picture life.",
                            NEAR, instead="Make ends each scene on a detail or a face when one was filmed.",
                            missing="asking for more close shots than the picker would choose", when="make", group="story"),
    "transit_shot": _t("Getting-there shots", "A walk, a train window, a car: the day moving between places.",
                       NEAR, instead="Make keeps every stop of the day, so the shots between them stay when they are good.",
                       missing="telling a travelling shot from any other", when="make", group="story"),
    "talk_then_show": _t("Say it, then show it", "She says what is coming; the next shots show it while she talks on.",
                         CAN, ("set_join",), "Her voice runs on over the shot after she speaks.",
                         needs="someone talking to the camera, with another shot after"),
    "keep_the_laughs": _t("The laughs stay in", "A laugh is kept and held, not trimmed away.",
                          CAN, ("choose_option",), "Make counts a laugh heard as worth more and holds it.",
                          needs="a laugh heard in a shot", when="make", group="story"),
    "sign_off": _t("A goodbye to end", "The video ends on her saying goodbye.", NEAR,
                   instead="Make ends on the last stop's strongest moment and holds it.",
                   missing="knowing which shot is the goodbye", when="make", group="story"),
    "loop_ending": _t("An ending that loops", "The last shot leads back into the first.", CANNOT,
                      missing="matching the last frame to the first", group="story"),
    # ---- sound ----------------------------------------------------------
    "sound_across_cut": _t("Sound across the cut", "One shot's sound runs on under the next, so the cut is heard later than it is seen.",
                           CAN, ("set_join",), "The sound of a shot carried over the cut after it.", group="sound"),
    "music_drop_out": _t("The music steps out", "The music leaves for a moment that matters, or for talk, and comes back.",
                         CAN, ("set_music",), "The music taken right down while someone talks to the camera.",
                         needs="music under the edit, and someone talking", group="sound"),
    "ambient_soundtrack": _t("The place's own sound", "No music: the room, the street, the kitchen are the soundtrack.",
                             CAN, ("set_music",), "The music taken out where nobody talks and the shot's own sound is left to carry it.",
                             needs="music under the edit", group="sound"),
    "song_per_chapter": _t("A song for each part", "The music changes with the part of the day.", CANNOT,
                           missing="more than one song under a video", group="sound"),
    "sound_effects": _t("Sound effects", "A whoosh on a move, a hit on a cut.",
                        CAN, ("set_music",), "Its own whoosh, swish and hit on the transitions that are really drawn.",
                        needs="music under the edit, and a transition that moves", group="sound"),
    # ---- words ----------------------------------------------------------
    "signpost_cards": _t("Signposts", "A few words where a part begins: the place, the time, what is next.",
                         CAN, ("add_overlay",), "A chapter title where each new place begins, from where and when it was filmed.",
                         needs="clips that carry a place or a time", group="words"),
    "subtitles": _t("Subtitles", "What is said, written out.",
                    CAN, ("add_overlay",), "Subtitles of what is said, heard on this Mac.",
                    needs="someone talking, and a Mac", when="make", group="words"),
    "thought_captions": _t("Her thoughts on screen", "Short lines in her own voice over the picture.", NEAR,
                           instead="Her own past lines are offered where the moment matches; VibeCut writes none for her.",
                           missing="nothing: writing her thoughts is left to her on purpose", group="words"),
    "written_narration": _t("The story told in writing", "Captions carry the story where nobody speaks.", NEAR,
                            instead="A line per stop from where and when it was filmed, and her own past lines first.",
                            missing="nothing: the words are hers to write", group="words"),
    # ---- design, from the brief's list ----------------------------------
    "handwritten_type": _t("Handwritten lettering", "Words that look written by hand.",
                           CAN, ("overlay_style",), "Captions in an open handwriting face (Caveat, Permanent Marker).", group="words"),
    "kinetic_type": _t("Words that move", "Words arrive one at a time, or type themselves.",
                       CAN, ("overlay_style",), "Captions that enter word by word or as typed.", group="words"),
    "chapter_cards": _t("Animated chapter cards", "A designed card opens each part.",
                        CAN, ("add_graphic",), "The Chapter opener and Title card graphics, drawn over her own frames.", group="design"),
    "location_labels": _t("Place labels", "A pin and a name where the video arrives somewhere.",
                          CAN, ("add_graphic",), "The Place pin graphic, from where the clip was filmed.",
                          needs="clips that carry a place", group="design"),
    "travel_map": _t("A travel map", "A drawn route between the day's stops.",
                     CAN, ("add_graphic",), "The Route map graphic, from the clips' own places.",
                     needs="two or more places in the day", group="design"),
    "stickers_doodles": _t("Stickers and doodles", "Small drawn marks: sparkles, a circle round something.",
                           NEAR, ("add_graphic",), instead="Sparkles, Circle it and the Beat sticker, drawn in code.",
                           missing="drawings made for this video (nothing is generated)", group="design"),
    "collage": _t("Scrapbook, collage, polaroid frames", "Several pictures arranged on one page.", CANNOT,
                  missing="more than one picture on screen at a time", group="layout"),
    "picture_in_picture": _t("Picture in picture", "A small picture over a large one.", CANNOT,
                             missing="more than one picture on screen at a time", group="layout"),
    "mask_reveal": _t("Mask reveals", "The picture appears through a shape.", CANNOT,
                      missing="masks in the preview and the export", group="layout"),
    "illustrations": _t("Hand-drawn illustration", "Drawings made for the video.", CANNOT,
                        missing="generating pictures, which VibeCut does not do", group="design"),
}

GROUPS = {"cut": "How shots meet", "motion": "Movement and speed", "story": "What is shown, and in what order",
          "sound": "Sound", "words": "Words on screen", "design": "Graphics", "layout": "More than one picture"}


def capability(tid: str) -> dict:
    """Can VibeCut do this, and how; else what it does instead, or what is missing."""
    t = LIBRARY[tid]
    out = {"id": tid, "name": t["name"], "does": t["does"], "purpose": t["purpose"], "group": t["group"], "when": t["when"]}
    if t["does"] == CAN:
        out.update(how=t["how"], ops=t["ops"], needs=t["needs"] or None)
    elif t["does"] == NEAR:
        out.update(instead=t["instead"], missing=t["missing"], ops=t["ops"])
    else:
        out.update(missing=t["missing"])
    return out


def for_model() -> str:
    """The registry as the AI is given it: what it may offer, what it must not."""
    lines = ["Techniques you can carry out (and only through the operations you have):"]
    lines += [f"- {t['name']}: {t['how']}" for t in LIBRARY.values() if t["does"] == CAN]
    lines.append("Techniques VibeCut can only come close to; say what it does instead:")
    lines += [f"- {t['name']}: {t['instead']}" for t in LIBRARY.values() if t["does"] == NEAR]
    lines.append("Techniques VibeCut cannot do; never offer or promise them, say what is missing:")
    lines += [f"- {t['name']}: needs {t['missing']}" for t in LIBRARY.values() if t["does"] == CANNOT]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# where editors use each one, read from the 101 breakdowns
# --------------------------------------------------------------------------

ROLE_WORDS = {"hook": "the opening", "setup": "arriving somewhere", "step": "the middle of an action", "payoff": "the moment a part builds to",
              "talk": "talking to the camera", "reaction": "a reaction or a laugh", "transit": "travelling between places",
              "detail": "a close detail", "title": "a shot that carries words", "outro": "the goodbye"}


@lru_cache(maxsize=1)
def _breakdowns() -> list[dict]:
    out = []
    for p in sorted(TASTE.glob("*.json")):
        try:
            d = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if d.get("editor") and d.get("shots"):
            out.append(d)
    return out


@lru_cache(maxsize=1)
def contexts() -> dict[str, dict]:
    """{technique: {videos, shots, share (of the vlogs that use it), roles: [(role, share, lift)], words}}
    from the editors' breakdowns. `roles` are the kinds of shot a technique
    sits on more than a vlog's shots usually are."""
    base: Counter = Counter()
    roles: dict[str, Counter] = {}
    vids: Counter = Counter()
    n_vid = 0
    for d in _breakdowns():
        n_vid += 1
        sh = d["shots"]
        base.update(s.get("role") for s in sh)
        for t in d["editor"].get("techniques") or []:
            vids[t["name"]] += 1
            for n in t.get("shots") or []:
                if 1 <= n <= len(sh):
                    roles.setdefault(t["name"], Counter())[sh[n - 1].get("role")] += 1
    total = sum(base.values()) or 1
    out = {}
    for tid, c in roles.items():
        n = sum(c.values())
        rows = sorted(((r, c[r] / n, (c[r] / n) / (base[r] / total)) for r in c if r and c[r] >= 3 and base[r]),
                      key=lambda x: -x[2])
        at = [(r, round(s, 2), round(l, 1)) for r, s, l in rows if l >= ROLE_LIFT and s >= 0.1][:3]
        out[tid] = {"videos": vids[tid], "of": n_vid, "shots": n, "share": round(vids[tid] / max(n_vid, 1), 2), "roles": at,
                    "words": ("Editors use it on " + " and ".join(ROLE_WORDS[r] for r, _, _ in at if r in ROLE_WORDS) + "."
                              if at else None)}
    return out


# --------------------------------------------------------------------------
# reading a video's techniques from its description
# --------------------------------------------------------------------------

def _v(s: dict, k: str) -> float:
    return float(s.get(k) or 0.0)


def _is_talk(s: dict) -> bool:
    return _v(s, "voice") >= TALK and _v(s, "face") >= ON_FACE


def _at(shots: list[dict], ks: list[int]) -> dict:
    a, z = shots[ks[0]], shots[ks[-1]]
    return {"t": round(a["t"], 2), "d": round(z["t"] + z["d"] - a["t"], 2), "shots": [k + 1 for k in ks]}


def read(desc: dict) -> dict:
    """{found: [{id, at: [{t, d, shots}], n, note}], not_read: [{id, why}]}.

    `desc` is a taste/describe.py description (a reel or a board). Each
    rule says what it rests on; when the description lacks that reading
    the technique is `not_read`, with why."""
    shots, joins = desc.get("shots") or [], desc.get("joins") or []
    have = set(desc.get("have") or [])
    words = desc.get("words")
    found: dict[str, dict] = {}
    skipped: dict[str, str] = {}

    def hit(tid: str, at: list[dict], note: str) -> None:
        if at:
            found[tid] = {"id": tid, "at": at[:60], "n": len(at), "note": note}

    def need(tid: str, *readings: str) -> bool:
        lack = [r for r in readings if r not in have]
        if lack:
            skipped[tid] = "needs " + " and ".join({"sound": "the sound read (a Mac)", "faces": "faces found (a Mac)",
                                                    "words": "the words on screen read (a Mac)",
                                                    "motion": "every frame"}.get(r, r) for r in lack)
        return not lack

    if not shots:
        return {"found": [], "not_read": [{"id": t, "why": "the video has no shots to read"} for t in LIBRARY]}
    usual = float(np.median([s["d"] for s in shots]))
    n_j = max(len(joins), 1)

    # how shots meet
    if need("jump_cuts", "motion"):
        jumps = [k + 1 for k, j in enumerate(joins) if j["kind"] == "jump" and k + 1 < len(shots)]
        if len(jumps) >= JUMP_MIN and len(jumps) / n_j >= JUMP_SHARE:
            hit("jump_cuts", [_at(shots, [k]) for k in jumps], f"{len(jumps)} of {len(joins)} cuts are jump cuts")
    if need("straight_cuts", "motion") and joins:
        # (a board's swipe or zoom is written as a cut with what is `drawn` over it: not plain)
        plain = sum(j["kind"] in ("cut", "jump") and not j.get("drawn") for j in joins) / n_j
        if plain >= CUT_SHARE:
            hit("straight_cuts", [{"t": 0.0, "d": round(float(desc.get("duration") or 0), 2), "shots": []}],
                f"{plain:.0%} of its cuts are plain")
    # the opening
    quick = 0
    for s in shots:
        if s["d"] < TEASER_LEN * usual:
            quick += 1
        else:
            break
    if quick >= TEASER_N and quick < len(shots) * 0.5:
        hit("teaser_open", [_at(shots, list(range(quick)))], f"it opens on {quick} quick shots before it settles")

    # sound against picture
    if need("talk_then_show", "sound", "faces"):
        at = []
        for k in range(len(shots) - 1):
            if _is_talk(shots[k]) and joins[k]["kind"] != "jump":
                run = []
                for m in range(k + 1, len(shots)):
                    if _v(shots[m], "voice") >= TALK and _v(shots[m], "face") <= NO_FACE:
                        run.append(m)
                    else:
                        break
                if run:
                    at.append(_at(shots, run))
        hit("talk_then_show", at, f"her voice runs on over the next picture {len(at)} time{'s' * (len(at) != 1)}")
        over = [_at(shots, [k]) for k, s in enumerate(shots) if _v(s, "voice") >= TALK and _v(s, "face") <= NO_FACE]
        if len(over) >= 2:
            hit("sound_across_cut", over, f"a voice is heard over {len(over)} shots with nobody in them")
        skipped.pop("sound_across_cut", None)
    else:
        skipped["sound_across_cut"] = skipped["talk_then_show"]
    if need("music_drop_out", "sound"):
        on = [_v(s, "music") for s in shots]
        at, k = [], 0
        while k < len(shots):
            if on[k] <= MUSIC_OFF:
                m = k
                while m + 1 < len(shots) and on[m + 1] <= MUSIC_OFF:
                    m += 1
                before = any(x >= MUSIC_ON for x in on[max(0, k - 3):k])
                after = any(x >= MUSIC_ON for x in on[m + 1:m + 4])
                if before and after and shots[m]["t"] + shots[m]["d"] - shots[k]["t"] >= DROP_MIN_S:
                    at.append(_at(shots, list(range(k, m + 1))))
                k = m + 1
            else:
                k += 1
        hit("music_drop_out", at, f"the music leaves and comes back {len(at)} time{'s' * (len(at) != 1)}")
        laughs = [_at(shots, [k]) for k, s in enumerate(shots) if _v(s, "laugh") >= LAUGH]
        hit("keep_the_laughs", laughs, f"a laugh is heard in {len(laughs)} shot{'s' * (len(laughs) != 1)}")
        skipped.pop("keep_the_laughs", None)
    else:
        skipped["keep_the_laughs"] = skipped["music_drop_out"]

    eye = "what it is for can't be told from measurements: it needs an editor's eye"
    for tid in LIBRARY:
        if tid in found or tid in skipped or tid in _RULED:
            continue
        if tid in TRIED:
            skipped[tid] = (f"a rule for it agreed with editors only {TRIED[tid]:.0%} of the time, which is too close "
                            "to a coin toss to say")
        else:
            skipped[tid] = ("can't be seen in the small frames the video is read at" if LIBRARY[tid]["group"] in ("layout", "design")
                            else eye)
    for f in found.values():
        f["agree"] = AGREE.get(f["id"])
        f["sure"] = (f["agree"] or 0) >= SURE
    order = list(LIBRARY)
    return {"found": sorted(found.values(), key=lambda f: order.index(f["id"])),
            "not_read": [{"id": t, "name": LIBRARY[t]["name"], "why": w}
                         for t, w in sorted(skipped.items(), key=lambda kv: order.index(kv[0]))]}


# techniques read() has a rule for: absent from `found` and `not_read` means "looked, and it isn't used"
_RULED = tuple(AGREE)


def agreement() -> list[dict]:
    """The rules against the editors' breakdowns, per technique: of the
    vlogs an editor said use it, how many the rules find (recall), and of
    those the rules find, how many an editor named (precision). The
    editors named "the techniques this video actually uses", a few shots
    each, so a rule finding more than they named is not always wrong."""
    rows = []
    got: dict[str, list[tuple[bool, bool]]] = {t: [] for t in _RULED}
    for d in _breakdowns():
        named = {t["name"] for t in d["editor"].get("techniques") or []}
        r = read(d)
        mine = {f["id"] for f in r["found"]}
        unread = {x["id"] for x in r["not_read"]}
        for t in _RULED:
            if t not in unread:
                got[t].append((t in mine, t in named))
    for t, pairs in got.items():
        tp = sum(a and b for a, b in pairs)
        fp = sum(a and not b for a, b in pairs)
        fn = sum(b and not a for a, b in pairs)
        tn = sum(not a and not b for a, b in pairs)
        rows.append({"id": t, "videos": len(pairs), "named": tp + fn, "found": tp + fp,
                     "recall": round(tp / (tp + fn), 2) if tp + fn else None,
                     "precision": round(tp / (tp + fp), 2) if tp + fp else None,
                     "balanced": round(((tp / (tp + fn) if tp + fn else 0) + (tn / (tn + fp) if tn + fp else 0)) / 2, 2)})
    return rows


# --------------------------------------------------------------------------
# carrying a technique over to the creator's own edit
# --------------------------------------------------------------------------

def view(board: dict, clips: dict, cat=None, fmt: str = "wide") -> dict:
    """The creator's edit as the same description a reel is read in, with
    each shot's entry key and place in the timeline beside it."""
    from taste import describe
    from . import export, timeline
    items = export.spans(timeline.layout(board))
    desc = describe.from_board(board, clips, cat, fmt)
    idx = [k for k, it in enumerate(items) if it["kind"] == "shot"]
    return {"desc": desc, "items": items, "idx": idx, "keys": [items[k]["key"] for k in idx]}


def place(tid: str, board: dict, v: dict, clips: dict) -> dict:
    """Where this technique belongs in the creator's edit, as operations.
    -> {ops, at: [seconds], why (when there is nowhere, or it isn't placed
    on an edit)}. The places come from her shots -- who talks, who is in
    the picture, where the music is -- never from the reel's timestamps."""
    from . import audiomix
    t = LIBRARY[tid]
    shots, keys, items, idx = v["desc"]["shots"], v["keys"], v["items"], v["idx"]
    have = set(v["desc"].get("have") or [])
    if t["does"] == CANNOT:
        return {"ops": [], "at": [], "why": f"VibeCut can't do this yet: it needs {t['missing']}."}
    if t["when"] == "make":
        return {"ops": [], "at": [], "why": "This is decided when the video is made, not added to one afterwards."}
    if tid == "straight_cuts":
        drawn = [j for j in v["desc"]["joins"] if j["kind"] not in ("cut", "jump") or j.get("drawn")]
        if not drawn:
            return {"ops": [], "at": [], "why": "Every cut in your video is already a plain cut."}
        return {"ops": [{"op": "set_transition", "all": True, "kind": "cut"}], "at": [j["t"] for j in drawn][:MAX_PLACED]}
    if tid in ("sound_across_cut", "talk_then_show"):
        if not {"sound", "faces"} <= have:
            return {"ops": [], "at": [], "why": "Your clips' sound and faces haven't been read (that needs a Mac), so the "
                                                "places where someone talks aren't known."}
        # as each cut sounds now: a cut she set by hand is hers and is left
        # alone; between two parts the sound already carries by default
        now = audiomix.joins_for(items, board.get("joins"))
        ops, at = [], []
        for n in range(len(shots) - 1):
            k = idx[n]
            if not _is_talk(shots[n]) or idx[n + 1] != k + 1 or shots[n + 1].get("same"):
                continue
            if now[k]["set"] or now[k]["sound"] != "cut" or not audiomix.fits(items, clips, k, "carry_out"):
                continue
            ops.append({"op": "set_join", "shot": keys[n], "sound": "carry_out"})
            at.append(round(shots[n]["t"] + shots[n]["d"], 2))
        if not ops:
            talks = sum(_is_talk(s) for s in shots)
            return {"ops": [], "at": [], "why": "Nobody talks to the camera in your video, so there is no voice to run on."
                    if not talks else "Where someone talks, the sound already runs on over the cut, you set that cut "
                    "yourself, or the clip ends too soon after it."}
        return {"ops": ops[:MAX_PLACED], "at": at[:MAX_PLACED]}
    if tid == "music_drop_out":
        mus = board.get("music") or {}
        if not mus.get("track"):
            return {"ops": [], "at": [], "why": "There is no music under your video to take out."}
        if not {"sound", "faces"} <= have:
            return {"ops": [], "at": [], "why": "Your clips' sound and faces haven't been read (that needs a Mac)."}
        ducks = [list(d) for d in mus.get("duck") or []]
        add = []
        for s in shots:
            a, z = max(0.0, s["t"] - TALK_EASE_S), s["t"] + s["d"] + TALK_EASE_S
            if _is_talk(s) and not any(d[0] <= s["t"] and d[1] >= s["t"] + s["d"] and float(d[2]) <= TALK_OUT for d in ducks):
                if add and a <= add[-1][1]:
                    add[-1][1] = round(z, 3)
                else:
                    add.append([round(a, 3), round(z, 3), TALK_OUT])
        if not add:
            return {"ops": [], "at": [], "why": "Nobody talks to the camera over the music, or it already steps out there."}
        return {"ops": [{"op": "set_music", **mus, "duck": ducks + add}], "at": [d[0] for d in add][:MAX_PLACED]}
    if t["does"] == NEAR:
        return {"ops": [], "at": [], "why": t["instead"]}
    return {"ops": [], "at": [], "why": "VibeCut can do this (" + t["how"] + ") but doesn't yet choose the places for it "
                                        "from a reel; it is in the editor."}


def carry(found: list[dict], board: dict, clips: dict, cat=None, fmt: str = "wide", only: list[str] | None = None) -> dict:
    """A reel's techniques against the creator's edit: for each, whether
    her edit already does it, and where it would go. -> {rows, ops}; `ops`
    are those of the techniques in `only` (all placeable ones when None),
    each technique's operations kept together and none twice."""
    v = view(board, clips, cat, fmt)
    mine = {f["id"]: f for f in read(v["desc"])["found"]}
    rows, ops, seen = [], [], set()
    for f in found:
        tid = f["id"]
        p = place(tid, board, v, clips)
        row = {**capability(tid), "note": f["note"], "n": f["n"], "at": f["at"][:12], "sure": f.get("sure", False),
               "agree": f.get("agree"), "where": (contexts().get(tid) or {}).get("words"),
               "yours": mine[tid]["note"] if tid in mine else None,
               "places": p["at"], "why": p.get("why"), "can_place": bool(p["ops"])}
        rows.append(row)
        if p["ops"] and (only is None or tid in only):
            for op in p["ops"]:
                key = json.dumps(op, sort_keys=True)
                if key not in seen:
                    seen.add(key)
                    ops.append(op)
    return {"rows": rows, "ops": ops}


# --------------------------------------------------------------------------
# a learnt reel's techniques, kept beside its style
# --------------------------------------------------------------------------

READING: dict[str, str] = {}      # reels being read now -> "reading" | an error to say


def _dir(rid: str) -> Path:
    from . import reference
    return reference.ref_dir(rid)


def describe_reel(rid: str, path: str, loaded=None, limit_s: float | None = None) -> dict:
    """Read the reel shot by shot (taste/describe.py: numbers only, its
    frames deleted after) and keep the description beside its style, so
    the techniques can be read again when the rules get better."""
    import shutil
    from taste import describe
    desc, extra = describe.from_video(path, id=rid, limit_s=limit_s, loaded=loaded, log=lambda *_: None)
    if extra.get("frames_dir"):
        shutil.rmtree(extra["frames_dir"], ignore_errors=True)
    (_dir(rid) / "description.json").write_text(json.dumps(desc))
    return desc


def of_reel(rid: str) -> dict:
    """{state: read | unread | reading | error, found, not_read, readings}."""
    p = _dir(rid) / "description.json"
    if rid in READING:
        return {"state": "reading"} if READING[rid] == "reading" else {"state": "error", "error": READING[rid]}
    if not p.exists():
        return {"state": "unread"}
    desc = json.loads(p.read_text())
    return {"state": "read", **read(desc), "readings": desc.get("have") or [], "seconds": desc.get("duration")}


def start_reading(rid: str) -> dict:
    """Read a reel learnt before techniques were (in the background)."""
    import threading
    from . import reference
    r = reference.load(rid)
    if not r:
        raise ValueError("no such reference")
    if READING.get(rid) == "reading" or (_dir(rid) / "description.json").exists():
        return of_reel(rid)
    import os
    if not os.path.isfile(r.get("path") or ""):
        raise ValueError("The reel's file isn't where it was any more, so it can't be read again. Learn it again from its link.")
    READING[rid] = "reading"

    def run() -> None:
        try:
            describe_reel(rid, r["path"], limit_s=reference.LIMIT_S)
            READING.pop(rid, None)
        except Exception as e:  # noqa: BLE001 -- said to the creator
            READING[rid] = str(e)[:300]
    threading.Thread(target=run, daemon=True).start()
    return of_reel(rid)


if __name__ == "__main__":
    for r in agreement():
        print(f"{r['id']:<20} videos {r['videos']:>3}  named {r['named']:>3}  found {r['found']:>3}  "
              f"recall {r['recall']}  precision {r['precision']}  balanced {r['balanced']}")
