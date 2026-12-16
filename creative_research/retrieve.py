"""Which patterns fit this footage and this request. Metadata only, every step shown.

    retrieve_editing_patterns(user_intent, footage_analysis, target_platform,
                              target_duration, user_preferences, top_k=5) -> dict

The baseline is deliberately plain: the request and the footage are turned
into tags from two small word tables, and a pattern is scored by tags it
shares. No embeddings: there is no measured benefit to point to yet, and a
score a person can read off the tags is worth more to the editing agent
than a nearer neighbour it can't explain. (If embeddings are tried later:
they would be of the library's own text, which is ours, never of a
creator's video.)

Rules, in order:
  1. A pattern whose `requires` footage isn't all there, or none of whose
     `requires_any` is, is left out, and the answer says what was missing.
     This is what keeps irrelevant references out: no laughing friends in
     the footage, no "arrive in the middle of the laugh".
  2. A pattern for another platform, or one the creator said to avoid, is
     left out.
  3. The rest are scored (WEIGHTS, priors) and picked greedily, each pick
     lowering the others that rest on the same footage, so five results
     cover five things the footage has rather than one thing five ways.
  4. One style profile and the anti-patterns that apply come back beside
     the picks, not among them.
"""

from __future__ import annotations

import re

from . import gaps
from .library import Library

# What the score is made of [priors; nothing here is fitted].
WEIGHTS = {"footage": 0.45, "intent": 0.35, "helps": 0.15, "preference": 0.15, "evidence": 0.05}
OVERLAP = 0.55          # a pick resting wholly on footage earlier picks used is scored this much of itself
GENERIC = 0.35          # footage score of a pattern that needs nothing in particular
SHORT_S = 90.0

FOOTAGE: dict[str, tuple[str, ...]] = {
    "talk_to_camera": ("talk to camera", "talking to camera", "talking head", "to the lens", "selfie talk", "vlogging to camera", "addressing camera"),
    "dialogue": ("dialogue", "conversation", "chatting", "talking with", "talking to friends", "banter"),
    "laughter": ("laugh", "giggl", "cracking up"),
    "reaction": ("reaction", "surprised", "laugh", "shocked", "expression"),
    "friends": ("friend", "roommate", "group", "squad", "classmates", "party"),
    "campus": ("campus", "university", "college", "quad", "lecture", "classroom", "library", "dorm"),
    "studying": ("study", "studying", "homework", "notes", "laptop", "exam", "reading"),
    "desk": ("desk", "laptop", "keyboard", "workspace"),
    "coffee": ("coffee", "latte", "espresso", "matcha"),
    "cafe": ("cafe", "café", "coffee shop", "bakery"),
    "food": ("food", "meal", "lunch", "dinner", "breakfast", "brunch", "plate", "dessert", "restaurant"),
    "eating": ("eating", "first bite", "tasting"),
    "cooking": ("cooking", "baking", "chopping", "kitchen"),
    "city": ("city", "street", "nyc", "new york", "downtown", "subway", "skyline"),
    "walking": ("walk", "walking", "strolling"),
    "transit": ("subway", "train", "bus", "car ", "driving", "commute", "airport", "taxi", "bike"),
    "travel": ("travel", "trip", "vacation", "abroad", "hotel", "sightseeing"),
    "landscape": ("landscape", "mountain", "beach", "ocean", "sunset", "view", "nature"),
    "wide": ("wide", "establishing", "skyline", "view", "landscape", "exterior"),
    "details": ("detail", "close-up", "close up", "closeup", "hands", "texture", "b-roll"),
    "hands": ("hands",),
    "home": ("home", "apartment", "bedroom", "room tour", "kitchen", "dorm"),
    "morning": ("morning", "wake", "sunrise"),
    "night": ("night", "evening", "late"),
    "dance": ("dance", "dancing", "choreo"),
    "performance": ("performance", "stage", "show", "concert", "recital"),
    "rehearsal": ("rehearsal", "practice", "practising", "practicing"),
    "outfit": ("outfit", "ootd", "fit check", "clothes", "fashion", "lookbook"),
    "makeup": ("makeup", "skincare", "getting ready", "grwm", "hair"),
    "mirror": ("mirror",),
    "movement": ("movement", "moving", "motion", "running", "dance", "walk", "spin", "action"),
    "natural_sound": ("natural sound", "ambient", "room tone", "asmr", "rain", "street noise", "environmental audio"),
    "voiceover": ("voiceover", "voice over", "narration"),
    "text_on_screen": ("text on screen", "captions", "on-screen text"),
    "mistakes": ("mistake", "blooper", "fail", "stumble", "messed up", "outtake"),
    "repetition": ("again and again", "repeated", "third coffee", "recurring", "keeps happening"),
    "photos": ("photo", "still image", "live photo"),
}

INTENTS: dict[str, tuple[str, ...]] = {
    "fun": ("fun", "playful", "happy", "upbeat"),
    "funny": ("funny", "comedic", "comedy", "humor", "humour", "hilarious", "meme"),
    "realistic": ("realistic", "real", "authentic", "honest", "unfiltered", "raw", "relatable"),
    "personality": ("personality", "chatty", "like me", "my voice", "relatable"),
    "calm": ("calm", "slow", "peaceful", "quiet", "relaxing", "silent"),
    "aesthetic": ("aesthetic", "pretty", "beautiful", "soft", "clean"),
    "cinematic": ("cinematic", "film", "filmic", "movie"),
    "cozy": ("cozy", "cosy", "warm", "homey"),
    "energetic": ("energetic", "hype", "high energy", "dynamic", "exciting"),
    "emotional": ("emotional", "nostalgic", "sentimental", "bittersweet", "heartfelt"),
    "informative": ("informative", "tutorial", "tips", "how i", "productive", "routine"),
    "story": ("story", "storytelling", "narrative", "vlog", "day in", "diary"),
    "minimal": ("minimal", "simple", "silent"),
    "fast": ("fast", "quick", "snappy", "chaotic"),
}

PLATFORMS = {"short": ("tiktok", "reel", "shorts", "short", "vertical"), "long": ("youtube", "long", "vlog", "wide")}


def _tags(text: str, table: dict[str, tuple[str, ...]]) -> list[str]:
    low = " " + re.sub(r"\s+", " ", text.lower()) + " "
    return [tag for tag, words in table.items() if tag.replace("_", " ") in low or any(w in low for w in words)]


def _flatten(x) -> str:
    """Whatever the caller has for a footage analysis, as text: a string, a list, or a dict of either."""
    if x is None:
        return ""
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        return " . ".join((k.replace("_", " ") if v is True else _flatten(v)) for k, v in x.items() if v not in (False, None))
    if isinstance(x, (list, tuple, set)):
        return " . ".join(_flatten(v) for v in x)
    return str(x)


def platform_of(target_platform: str | None, target_duration: float | None) -> str | None:
    low = (target_platform or "").lower()
    if any(w in low for w in PLATFORMS["short"]) and "youtube" not in low.replace("youtube shorts", ""):
        return "short"
    if target_duration is not None:
        return "short" if target_duration <= SHORT_S else "long"
    return "long" if any(w in low for w in PLATFORMS["long"]) else None


def retrieve_editing_patterns(user_intent: str, footage_analysis=None, target_platform: str | None = None,
                              target_duration: float | None = None, user_preferences: dict | None = None,
                              top_k: int = 5, library: Library | None = None) -> dict:
    """Patterns for this footage and request, as JSON the editing agent can read. Changes nothing."""
    lib = library or Library()
    prefs = user_preferences or {}
    # Explicit tags in the analysis are taken as given; the rest is read from its words.
    given = footage_analysis.get("tags", []) if isinstance(footage_analysis, dict) else []
    have = sorted(set(_tags(_flatten(footage_analysis), FOOTAGE)) | {t for t in given if t in FOOTAGE})
    want = sorted(set(_tags(user_intent or "", INTENTS)) | set(_tags(_flatten(prefs.get("style")), INTENTS)))
    # What the request names is footage too only if the analysis has it: "college vlog" does not conjure a campus.
    plat = platform_of(target_platform, target_duration)
    avoid = set(prefs.get("avoid") or [])
    prefer = set(prefs.get("prefer") or [])
    caps = gaps.capabilities()

    scored, left_out = [], []
    for p in lib.active():
        missing = [t for t in p["requires"] if t not in have]
        if p["requires_any"] and not set(p["requires_any"]) & set(have):
            missing.append("one of: " + ", ".join(p["requires_any"]))
        why_not = None
        if missing:
            why_not = "footage lacks " + "; ".join(missing)
        elif p["platforms"] and plat and plat not in p["platforms"]:
            why_not = f"for {' / '.join(p['platforms'])} videos, this is a {plat} one"
        elif avoid & ({p["id"], p["kind"]} | set(p["vibecut"]["techniques"])):
            why_not = "the creator said to avoid it"
        if why_not:
            left_out.append({"id": p["id"], "why": why_not})
            continue
        used = sorted((set(p["requires"]) | set(p["requires_any"]) | set(p["helps"])) & set(have))
        core = sorted((set(p["requires"]) | set(p["requires_any"])) & set(have))
        hit = sorted(set(p["intents"]) & set(want))
        parts = {
            "footage": 1.0 if core else GENERIC,
            "intent": (len(hit) / max(1, min(len(want), len(p["intents"])))) if p["intents"] and want else (0.0 if p["intents"] else GENERIC),
            "helps": len(set(p["helps"]) & set(have)) / len(p["helps"]) if p["helps"] else 0.0,
            "preference": 1.0 if prefer & ({p["id"], p["kind"], p["vibecut"]["direction"]} | set(p["intents"])) else 0.0,
            # Seen in analysed references by more than one creator: a little, and it says so. Never a platform number.
            "evidence": 1.0 if p["support"]["creators"] >= 2 else 0.0,
        }
        score = sum(WEIGHTS[k] * v for k, v in parts.items())
        scored.append({"p": p, "score": score, "parts": parts, "used": used, "core": core, "intent": hit})

    def card(s: dict, score: float) -> dict:
        p = s["p"]
        return {"id": p["id"], "kind": p["kind"], "name": p["name"], "trigger": p["trigger"], "goal": p["goal"],
                "operations": p["operations"], "avoid_when": p["avoid_when"], "score": round(score, 3),
                "why": {"footage_matched": s["used"], "intent_matched": s["intent"],
                        "parts": {k: round(v, 2) for k, v in s["parts"].items()}},
                "confidence": p["confidence"], "confidence_basis": p["confidence_basis"],
                "support": {"references": p["support"]["references"], "creators": p["support"]["creators"]},
                "source": sorted({x["source"] for x in p["provenance"]}),
                "vibecut": gaps.status(p, caps), "restrictions": p["restrictions"]}

    by_kind = lambda k: [s for s in scored if s["p"]["kind"] == k]
    pool = [s for s in scored if s["p"]["kind"] not in ("style_profile", "anti_pattern")]
    picks, covered = [], set()
    while pool and len(picks) < top_k:
        def now(s):
            # The more of its footage an earlier pick already rests on, the less it adds.
            share = len(set(s["core"]) & covered) / len(s["core"]) if s["core"] else 0.0
            return s["score"] * (1.0 - (1.0 - OVERLAP) * share)
        best = max(pool, key=lambda s: (round(now(s), 6), s["p"]["id"]))
        if now(best) <= WEIGHTS["footage"] * GENERIC and picks:
            break   # nothing left that rests on this footage or this request
        picks.append(card(best, now(best)))
        covered |= set(best["core"])
        pool.remove(best)

    styles = sorted(by_kind("style_profile"), key=lambda s: (-s["score"], s["p"]["id"]))
    antis = sorted(by_kind("anti_pattern"), key=lambda s: (-s["score"], s["p"]["id"]))
    return {
        "query": {"intent": user_intent, "intent_tags": want, "footage_tags": have, "platform": plat,
                  "target_duration_s": target_duration, "prefer": sorted(prefer), "avoid": sorted(avoid)},
        "library_version": lib.version,
        "method": "metadata tags, no embeddings; weights are priors",
        "patterns": picks,
        "style_profile": card(styles[0], styles[0]["score"]) if styles and styles[0]["parts"]["footage"] == 1.0 else None,
        "anti_patterns": [card(s, s["score"]) for s in antis],
        "left_out": sorted(left_out, key=lambda r: r["id"]),
        "notes": ([] if have else ["no footage tags were recognised: results rest on the request alone"]) +
                 ([] if lib.version else ["the library is empty: run `python -m creative_research library init`"]),
    }
