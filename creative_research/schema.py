"""What an analysis of one reference looks like, and the check every one passes.

An analysis is a list of *findings*, each about one aspect of the edit at
one of six levels, and each saying what kind of statement it is:

    observed        seen or heard directly in the video, with the time
    approximate     a measurement the sampling can only estimate (a shot
                    length read at one frame a second is this, never
                    "observed")
    interpretation  a reading of why the editor did it
    unavailable     the analyser could not tell; kept, so "not checked"
                    never reads as "not there"

plus the general *patterns* the video shows (the unit the library is built
from) and our own *assessment* against the rubric. Nothing here may carry
the creator's words: a statement describes the technique, and anything
quoted at length is cut by `check()`.
"""

from __future__ import annotations

import re

from .rubric import DIMENSIONS

BASES = ("observed", "approximate", "interpretation", "unavailable")

LEVELS: dict[str, tuple[str, ...]] = {
    "macro": ("opening_hook", "narrative_premise", "chapters", "pacing_arc", "emotional_progression",
              "setup_and_payoff", "recurring_motifs", "ending_and_callback"),
    "scene": ("establishing_shots", "action_shots", "detail_shots", "b_roll", "reaction_shots", "dialogue_scenes",
              "location_transitions", "visual_continuity", "narrative_relationships"),
    "micro": ("shot_duration", "cut_motivation", "jump_cuts", "match_cuts", "punch_ins", "freeze_frames",
              "speed_changes", "motion_graphics", "comedic_pauses", "intentional_repetition", "retained_imperfection"),
    "audio": ("dialogue_preservation", "original_sound", "environmental_audio", "music_entry_exit", "music_ducking",
              "silence", "sound_effects", "j_and_l_cuts", "sound_vs_cut"),
    "typography": ("typeface_category", "font_size", "font_weight", "caption_placement", "caption_density",
                   "animation_style", "handwriting", "doodles", "graphic_overlays", "text_hierarchy",
                   "captions_and_humor"),
    "personality": ("humor_style", "narrative_perspective", "authenticity", "emotional_intimacy", "visual_identity",
                    "audience_relationship"),
}

KINDS = ("editing_pattern", "scene_strategy", "conditional_rule", "audio_treatment", "typography_system",
         "narrative_template", "style_profile", "anti_pattern")

STATEMENT_WORDS, QUOTE_WORDS = 45, 4
STAMP = re.compile(r"^(\d{1,3}):([0-5]\d)$")
SNAKE = re.compile(r"^[a-z][a-z0-9_]{2,60}$")
_QUOTED = re.compile(r"[\"“”「」『』]([^\"“”「」『』]{1,400})[\"“”「」『』]")


def unquote(text: str) -> str:
    """Take out anything quoted longer than a label: the engine keeps technique, not a creator's words."""
    return _QUOTED.sub(lambda m: m.group(0) if len(m.group(1).split()) <= QUOTE_WORDS else "[their words]", text)


def _words(text, cap: int) -> str:
    return " ".join(unquote(str(text or "")).split()[:cap])


def _stamps(xs) -> list[str]:
    return [s for s in (xs or []) if isinstance(s, str) and STAMP.match(s)][:8]


def stamp_s(s: str) -> float:
    m = STAMP.match(s)
    return int(m.group(1)) * 60 + int(m.group(2))


def _strs(xs, cap_items: int = 8, cap_words: int = 14) -> list[str]:
    return [w for w in (_words(x, cap_words) for x in (xs or []) if isinstance(x, str)) if w][:cap_items]


def check(raw: dict) -> tuple[dict, list[str]]:
    """A provider's answer, held to the schema. Returns what stands and why each dropped piece was dropped."""
    dropped: list[str] = []
    out = {"summary": {}, "findings": [], "patterns": [], "assessment": {}, "limits": _strs(raw.get("limits"), 12, 30)}
    s = raw.get("summary") or {}
    out["summary"] = {"premise": _words(s.get("premise"), 25), "format": _words(s.get("format"), 3),
                      "length_s_approx": s.get("length_s_approx") if isinstance(s.get("length_s_approx"), (int, float)) else None}
    for f in raw.get("findings") or []:
        lvl, asp, basis = f.get("level"), f.get("aspect"), f.get("basis")
        if lvl not in LEVELS or asp not in LEVELS[lvl]:
            dropped.append(f"finding with unknown level/aspect {lvl}/{asp}")
            continue
        if basis not in BASES:
            dropped.append(f"{lvl}/{asp}: no basis given")
            continue
        at = _stamps(f.get("at"))
        if basis == "observed" and not at:
            # A fact with no moment to check it against is not kept as a fact.
            basis = "interpretation"
            dropped.append(f"{lvl}/{asp}: said observed with no time; kept as interpretation")
        m = f.get("measure")
        measure = None
        if isinstance(m, dict) and isinstance(m.get("value"), (int, float)) and m.get("unit"):
            measure = {"value": float(m["value"]), "unit": _words(m["unit"], 4)}
            if basis == "observed" and f.get("by") != "local_measurement":
                basis = "approximate"   # a number read from sampled frames is an estimate
        st = _words(f.get("statement"), STATEMENT_WORDS)
        if not st:
            dropped.append(f"{lvl}/{asp}: empty")
            continue
        out["findings"].append({"level": lvl, "aspect": asp, "statement": st, "basis": basis, "at": at,
                                "measure": measure, **({"by": f["by"]} if f.get("by") else {}),
                                **({"pass": f["pass"]} if f.get("pass") else {})})
    for p in raw.get("patterns") or []:
        name = str(p.get("pattern") or "").strip().lower().replace(" ", "_").replace("-", "_")
        if not SNAKE.match(name) or p.get("kind") not in KINDS:
            dropped.append(f"pattern {name or '?'}: bad name or kind")
            continue
        ops = _strs(p.get("operations"))
        if not ops or not _words(p.get("trigger"), 20):
            dropped.append(f"pattern {name}: no trigger or operations")
            continue
        out["patterns"].append({"pattern": name, "kind": p["kind"], "trigger": _words(p.get("trigger"), 20),
                                "goal": _words(p.get("goal"), 20), "operations": ops,
                                "avoid_when": _strs(p.get("avoid_when")), "needs": _strs(p.get("needs"), 8, 3),
                                "at": _stamps(p.get("at")),
                                "basis": p.get("basis") if p.get("basis") in BASES[:3] else "interpretation"})
    for dim, a in (raw.get("assessment") or {}).items():
        if dim not in DIMENSIONS or not isinstance(a, dict):
            continue
        sc = a.get("score")
        reasons = _words(a.get("reasons"), 40)
        if not isinstance(sc, (int, float)) or not 1 <= sc <= 5 or not reasons:
            dropped.append(f"assessment {dim}: no score in 1-5 or no reason")
            continue
        out["assessment"][dim] = {"score": int(round(sc)), "reasons": reasons, "evidence": _stamps(a.get("evidence"))}
    return out, dropped


def prompt(window: tuple[float, float] | None = None, fps: float = 1.0, dense: bool = False) -> str:
    """The brief sent with the video. One prompt for every provider."""
    levels = "\n".join(f"  {lvl}: {', '.join(asp)}" for lvl, asp in LEVELS.items())
    scope = ("Only the stretch you were given is in front of you; say nothing about the rest."
             if window else "You have the whole video.")
    focus = ("This pass samples the opening densely. Concentrate on the micro level: shot lengths, what motivates each "
             "cut, punch-ins, jump cuts, freeze frames, speed changes, on-screen text timing."
             if dense else "Cover all six levels.")
    return f"""You are a senior video editor reviewing someone else's finished video to learn how it was cut. Report only what you can see and hear in the video itself. Never use the title, description, thumbnail, channel or what you know about the creator. {scope} {focus}

You see about {fps:g} frame(s) per second, so cuts faster than that can be missed: any shot length or count you give is an estimate.

Answer with one JSON object and nothing else:
{{
 "summary": {{"premise": "<what the video promises, your words, <=25 words>", "format": "<long vlog | short | film | tutorial | other>", "length_s_approx": <number>}},
 "findings": [{{"level": "<level>", "aspect": "<aspect>", "statement": "<<=45 words>", "basis": "<observed | approximate | interpretation | unavailable>", "at": ["MM:SS", ...], "measure": {{"value": <number>, "unit": "<s | per_min | share | count | frame_height_share>"}} or null}}],
 "patterns": [{{"pattern": "<snake_case general name>", "kind": "<{' | '.join(KINDS)}>", "trigger": "<the situation in footage that calls for it>", "goal": "<what it does for the viewer>", "operations": ["<editing step>", ...], "avoid_when": ["<when it would hurt>", ...], "needs": ["<kind of footage it needs, 1-3 words>", ...], "at": ["MM:SS", ...], "basis": "<observed | approximate | interpretation>"}}],
 "assessment": {{"<dimension>": {{"score": <1-5>, "reasons": "<<=40 words>", "evidence": ["MM:SS", ...]}}}},
 "limits": ["<what you could not judge and why>", ...]
}}

Levels and their aspects (use these exact names; give a finding for every aspect, with basis "unavailable" where you cannot tell):
{levels}

Basis:
  observed: you saw or heard it; give the times. Never for a number.
  approximate: a number or a count estimated from sampled frames.
  interpretation: your reading of the editor's intent.
  unavailable: you cannot tell from what you were given; say why in the statement.

Patterns: 4 to 10 techniques a different editor could apply to different footage, each written as a condition and steps, not as a description of this video. Include anti-patterns only if the video shows a mistake.

Assessment dimensions (your subjective estimate, 1 = weak, 5 = excellent, with the moments that show it): {', '.join(DIMENSIONS)}.

Rules: times as MM:SS from the start of the video. Do not quote speech, captions or lyrics; describe what the words do. Do not name the creator, songs or brands. If the video cannot be opened, answer {{"limits": ["<why>"]}} only."""
