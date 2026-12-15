"""Our own creative assessment: ten things an editor would judge, scored 1-5 with reasons.

This is a subjective estimate by a model (or a person), kept with the
reasons and the moments that show it. It is never computed from, mixed
with or shown as a platform number: `assess()` takes only an analysis and
has no access to a candidate's `platform` block. A video with few views
can score well here and a popular one badly; nothing links the two.
"""

from __future__ import annotations

DIMENSIONS: dict[str, str] = {
    "opening_effectiveness": "Does the first few seconds give a reason to keep watching?",
    "narrative_clarity": "Can a viewer say what the video is about and where it is going?",
    "intentional_pacing": "Do shot lengths change for a reason, or tick along at one interval?",
    "personality": "Could this only have been made by this person?",
    "audio_design": "Are voice, the place's own sound, music and silence each used on purpose?",
    "typography": "Do the words on screen have one system and a job?",
    "continuity": "Do neighbouring shots belong together in space, time and motion?",
    "emotional_engagement": "Does it make the viewer feel something specific?",
    "originality": "Does it do something its genre usually doesn't?",
    "relevance_to_target_users": "Could someone with a phone full of clips of their own day learn from it?",
}

LABEL = "VibeCut creative assessment (subjective, not a YouTube metric)"


def assess(analysis: dict) -> dict:
    """The assessment of one analysis as a record: every dimension, scored or said to be unjudged."""
    got = analysis.get("assessment") or {}
    rows = {}
    for dim, question in DIMENSIONS.items():
        a = got.get(dim)
        rows[dim] = ({"question": question, "score": a["score"], "reasons": a["reasons"], "evidence": a["evidence"]}
                     if a else {"question": question, "score": None, "reasons": "not judged", "evidence": []})
    judged = [r["score"] for r in rows.values() if r["score"] is not None]
    return {"label": LABEL, "by": analysis.get("provider"), "model": analysis.get("model"),
            "dimensions": rows, "judged": len(judged), "of": len(DIMENSIONS),
            # No single overall score: ten different judgements don't add up to one.
            "strong": sorted(d for d, r in rows.items() if (r["score"] or 0) >= 4),
            "weak": sorted(d for d, r in rows.items() if r["score"] is not None and r["score"] <= 2)}
