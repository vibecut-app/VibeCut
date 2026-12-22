"""Names for what the measurements show, and what each name rests on.

The taxonomy is the reusable part of a film study: a list of things an
editor did that can be found again in another film, or asked of VibeCut's
own cuts. Every technique here has

  what   the thing itself, in editing terms
  why    why it works on a viewer (the craft argument, not a measurement)
  test   the numbers that must hold for a cut or a shot to be given the name
  needs  the readings it rests on (motion, stills, sound, Apple's readers)

and every *instance* carries the numbers it was named from and a
confidence: high when the test is passed with room to spare on a reading
that can be trusted there, low when it is near the limit or one side of
the cut is a stepped passage (hyperlapse, stop motion), where frame-to-frame
flow is a guess.

A name is never given from a title, a description or what a film is said
to contain. The limits are priors, to be calibrated across the reference
set; they are in one place so that can be done.
"""

from __future__ import annotations

LIMITS = {
    "carry_cos": 0.7,        # movement in the same direction either side
    "carry_speed": 0.08,     # frame widths per second each side must be moving
    "zoom_rate": 0.12,       # relative size change per second that counts as a push or a pull
    "shape_light": 0.45,     # light-map correlation of a graphic match
    "shape_edge": 0.45,
    "same_colour": 0.3,      # histogram step under which two frames are the same scene
    "eye_near": 0.10,        # attention within this share of the frame either side
    "lines_near": 0.12,      # vanishing points this close: the lines carry on
    "whip_speed": 1.2,       # frame widths per second
    "whip_sharp": 0.7,       # outgoing sharpness against the shot's own usual
    "hit_near": 0.05,        # seconds from a cut to a hit
    "light_step": 60.0,      # mean luma step (0-255) of a smash from dark to bright or back
    "symmetry": 0.5,
    "ramp_ratio": 4.0,       # speed late in the shot against early (or the reverse)
}

TAXONOMY = {
    "cut_on_hit": {
        "name": "Cut on a hit",
        "what": "The picture changes on the same instant as a strong sound: a drum, a door, a clap.",
        "why": "The ear confirms the eye. The cut feels caused by the sound rather than chosen by an editor, so even a hard change of place reads as intended.",
        "test": "a strong onset (top third by strength) within 50 ms of the cut",
        "needs": ["motion", "audio"],
    },
    "movement_carried": {
        "name": "Movement carried across the cut",
        "what": "The camera is moving the same way, at a similar speed, on both sides of the cut.",
        "why": "The viewer's eyes are already travelling in that direction; the new shot arrives moving with them, so the change of content hides inside one continuous gesture.",
        "test": "both sides move faster than 0.08 frame widths a second and their directions agree (cosine >= 0.7)",
        "needs": ["motion"],
    },
    "movement_reversed": {
        "name": "Movement reversed at the cut",
        "what": "The camera moves one way out of the cut and the opposite way into it.",
        "why": "A deliberate collision. The reversal is felt as an accent, which is why it tends to sit on a strong beat.",
        "test": "both sides moving, directions opposed (cosine <= -0.7)",
        "needs": ["motion"],
    },
    "push_carried": {
        "name": "A push-in (or pull-out) carried through places",
        "what": "The outgoing shot is pushing in and the incoming shot is pushing in too, somewhere else.",
        "why": "Scale change is the strongest motion cue there is. Keeping its sign and rate across a cut makes separate places feel like stations on one move forward.",
        "test": "zoom of the same sign and at least 0.12 a second on both sides",
        "needs": ["motion"],
    },
    "graphic_match": {
        "name": "Graphic match",
        "what": "The last frame and the first frame share a shape: the same pattern of light and dark, or the same outlines, in the same place.",
        "why": "For a few frames the new picture is read as the old one transformed. The mind compares the two things that share the shape, which is how a cut makes a comparison without a word.",
        "test": "the two frames' coarse light maps or edge maps correlate at 0.45 or more while their colours say they are different pictures",
        "needs": ["still"],
    },
    "eye_held": {
        "name": "Eye held in place",
        "what": "The thing looked at before the cut and the thing to look at after it are in the same part of the frame.",
        "why": "It takes a viewer a few frames to find the subject of a new shot. If it is already where they are looking, a shot of four frames can still be read; this is what makes very fast cutting legible.",
        "test": "Apple's attention centre moves less than 0.10 of the frame across the cut",
        "needs": ["still", "apple vision"],
    },
    "lines_held": {
        "name": "Leading lines carried on",
        "what": "Both frames have slanted lines meeting at a point (a road, a corridor, rails), and the two points are in the same place.",
        "why": "Perspective lines pull the eye to where they meet. Two shots that meet at the same point are entered the same way, so a road can turn into a corridor without the eye leaving its track.",
        "test": "a vanishing point found in both frames, less than 0.12 of the frame apart",
        "needs": ["still"],
    },
    "symmetry_held": {
        "name": "Centred frame to centred frame",
        "what": "Both frames are symmetrical about the middle.",
        "why": "A centred, symmetrical frame has one obvious place to look. A run of them can be cut at any speed.",
        "test": "left-right symmetry of 0.5 or more on both sides",
        "needs": ["still"],
    },
    "whip": {
        "name": "Whip out of the shot",
        "what": "The outgoing shot ends in a fast, smeared move and the cut sits inside the smear.",
        "why": "Motion blur removes the detail a viewer would use to notice the join.",
        "test": "outgoing camera speed of 1.2 frame widths a second or more with the last frames less sharp than the shot's usual",
        "needs": ["motion"],
    },
    "covered_join": {
        "name": "A join made through a cover",
        "what": "Something fills or smears the frame for a few frames (a whip, a body or a hand passing the lens, a flare) and the next shot is there when it clears.",
        "why": "For those frames there is no picture to compare, so the change of place is not seen as a cut. What covered the lens seems to have carried the viewer.",
        "test": "two or more breaks no more than five frames apart, with the frames between them less than 0.6 as sharp as the footage either side",
        "needs": ["motion"],
    },
    "smash_light": {
        "name": "Smash in light",
        "what": "A cut from a dark frame to a bright one, or the reverse.",
        "why": "The pupil's own reaction makes the cut physical. Used on a downbeat it is a visual drum hit.",
        "test": "mean brightness steps by 60 or more (of 255) at the cut",
        "needs": ["still"],
    },
    "texture_switch": {
        "name": "Stepped time against flowing time",
        "what": "A cut between a passage where every frame is a separate photograph (hyperlapse, timelapse, stop motion) and footage played as filmed.",
        "why": "Two kinds of time. Stepped footage compresses and feels mechanical; live footage breathes. Alternating them resets attention the way a change of instrument does.",
        "test": "one side of the cut is a stepped or stop-motion shot and the other is live",
        "needs": ["motion"],
    },
    "flash": {
        "name": "Flash frame",
        "what": "A shot of one or two frames.",
        "why": "Too short to read, long enough to feel: it works as punctuation, not as a picture.",
        "test": "a shot of two frames or fewer",
        "needs": ["motion"],
    },
    "same_subject": {
        "name": "Same subject, new position",
        "what": "Both sides of the cut show the same thing, from nearer, further or the side: a jump cut, a punch-in or a step back.",
        "why": "The subject stays; only the viewer moves. A run of these walks toward or away from a thing in steps, which gives a single place the energy of a montage.",
        "test": "the two frames' outlines correlate at 0.45 or more and their colours are close (histogram step under 0.3), so it is the same scene rather than a rhyme between two",
        "needs": ["still"],
    },
    "stepped_time": {
        "name": "Stepped time (hyperlapse, timelapse)",
        "what": "A shot in which each frame is a new photograph of a continuing place.",
        "why": "It travels a long way or a long time in a second while staying sharp, so it can carry geography that live footage would need half a minute for.",
        "test": "inside the shot, consecutive frames are typically less alike than 0.78 after the camera's own move is removed, with no repeated frames",
        "needs": ["motion"],
    },
    "stop_motion": {
        "name": "Stop motion / held cadence",
        "what": "A shot whose pictures are each held for two or more frames.",
        "why": "The stutter reads as handmade. Against smooth footage it marks the passage as a different register: a title, a joke, an object brought to life.",
        "test": "at least 30% of the shot's frames repeat the one before, in runs of a regular length",
        "needs": ["motion"],
    },
    "freeze": {
        "name": "Held frame",
        "what": "A shot that is one picture, not moving.",
        "why": "After fast cutting, stillness is the loudest thing available.",
        "test": "at least 90% of the shot's frames repeat the one before",
        "needs": ["motion"],
    },
    "speed_change": {
        "name": "Speed change inside a shot",
        "what": "The movement in a shot becomes several times faster or slower part-way through.",
        "why": "A ramp lets one shot both show a thing and get out of it quickly; the fast part usually leads into the cut.",
        "test": "camera speed in one third of a live shot is at least 4 times the speed in another, on a reading the flow can be trusted for. This cannot tell a ramp made in the edit from a camera that really sped up.",
        "needs": ["motion"],
    },
    "burst": {
        "name": "Burst",
        "what": "Four or more shots in a row of half a second or less.",
        "why": "Past a certain rate the shots stop being read one by one and are felt as a texture. It raises the pulse and makes the next long shot land.",
        "test": "a run of at least four consecutive shots each 0.5 s or shorter",
        "needs": ["motion"],
    },
    "hold": {
        "name": "Held breath",
        "what": "A shot at least three times as long as the shots around it.",
        "why": "Pace is only felt as change. The hold is where the film lets the viewer look.",
        "test": "a shot of a second or more that is at least 3 times the usual length of its eight neighbours",
        "needs": ["motion"],
    },
    "strobe": {
        "name": "Strobe",
        "what": "One shot interrupted by single frames of another look, back and forth.",
        "why": "Flicker is felt in the body before it is read. Editors use it for titles and drops.",
        "test": "two cuts at most 8 frames apart where the frame before the first and the frame after the second are the same picture",
        "needs": ["motion"],
    },
    "photo_burst": {
        "name": "A barrage of single frames",
        "what": "A second or two in which every frame, or every few frames, is a different photograph, usually of one subject from many angles.",
        "why": "No single picture can be read, so the subject is felt as a whole: its texture, its scale, the fact of being surrounded by it. It is the fastest thing an edit can do, and it makes whatever follows feel calm.",
        "test": "four or more cuts in a row no more than five frames apart, the frames between them as sharp as the footage around",
        "needs": ["motion"],
    },
    "push_chain": {
        "name": "A chain of pushes",
        "what": "Three or more shots in a row that all push in (or all pull out).",
        "why": "The move becomes the subject. Each location is one step deeper along the same line.",
        "test": "three or more consecutive shots whose own zoom is of one sign and at least 0.12 a second",
        "needs": ["motion"],
    },
    "colour_thread": {
        "name": "A colour carried from shot to shot",
        "what": "Three or more shots in a row, of different subjects, share one strong accent colour.",
        "why": "Colour is read before content. A red detail in each of five shots makes them one phrase, and lets the editor change subject, scale and place without the sequence falling apart.",
        "test": "three or more shots, with at most one shot between them that lacks it, whose strongest saturated colour (covering at least 3% of the frame) is the same or a neighbour on the colour wheel; held against the same shots in random order",
        "needs": ["still"],
    },
    "soft_join": {
        "name": "Dissolve, dip or fade",
        "what": "One shot becomes the next over several frames.",
        "why": "It says time has passed, or lets two pictures be seen as one for a moment.",
        "test": "cutgrammar.style.transitions finds a blend, a dip to black or a flash at the join",
        "needs": ["motion"],
    },
}


def _conf(margin: float, trusted: bool) -> str:
    """margin: how far past the limit, as a share of the limit."""
    if not trusted:
        return "low"
    return "high" if margin >= 0.5 else "medium" if margin >= 0.15 else "low"


def name_cut(c: dict, tex_out: dict, tex_in: dict) -> list[dict]:
    """The techniques a measured cut (pairs.measure) qualifies for."""
    L = LIMITS
    out: list[dict] = []
    flow_ok = (c.get("flow_conf") or 0) >= 0.5 and not c.get("stepped_side")

    snd = c.get("sound") or {}
    if snd.get("onset") is not None and abs(snd["onset"]) <= L["hit_near"] and snd.get("strong"):
        out.append({"id": "cut_on_hit", "confidence": "high" if abs(snd["onset"]) <= 0.025 else "medium",
                    "numbers": {"offset_s": snd["onset"], "strength": snd.get("onset_strength"), "band": snd.get("onset_band")}})

    d = c.get("direction")
    if d and min(c["speed"]["out"], c["speed"]["in"]) >= L["carry_speed"]:
        if d["cos"] >= L["carry_cos"]:
            out.append({"id": "movement_carried", "confidence": _conf((d["cos"] - L["carry_cos"]) / (1 - L["carry_cos"]) * 0.6, flow_ok),
                        "numbers": {"cos": d["cos"], "speed_out": c["speed"]["out"], "speed_in": c["speed"]["in"]}})
        elif d["cos"] <= -L["carry_cos"]:
            out.append({"id": "movement_reversed", "confidence": _conf((-d["cos"] - L["carry_cos"]) / (1 - L["carry_cos"]) * 0.6, flow_ok),
                        "numbers": {"cos": d["cos"], "speed_out": c["speed"]["out"], "speed_in": c["speed"]["in"]}})

    zo, zi = c["zoom"]["out"], c["zoom"]["in"]
    if abs(zo) >= L["zoom_rate"] and abs(zi) >= L["zoom_rate"] and zo * zi > 0:
        out.append({"id": "push_carried", "confidence": _conf(min(abs(zo), abs(zi)) / L["zoom_rate"] - 1, flow_ok),
                    "numbers": {"zoom_out": zo, "zoom_in": zi, "direction": "in" if zo > 0 else "out"}})

    sh = c["shape"]
    if sh["edge"] >= L["shape_edge"] and c["light"]["colour"] < L["same_colour"]:
        out.append({"id": "same_subject", "confidence": _conf(sh["edge"] / L["shape_edge"] - 1, True),
                    "numbers": {"edge_map": sh["edge"], "colour_step": c["light"]["colour"]}})
    elif sh["light"] >= L["shape_light"] or sh["edge"] >= L["shape_edge"]:
        # a light map alone is weak evidence (two frames lit from above agree);
        # outlines agreeing as well is what a designed match looks like
        both = sh["light"] >= L["shape_light"] and sh["edge"] >= 0.25
        out.append({"id": "graphic_match",
                    "confidence": "high" if both and max(sh["light"], sh["edge"]) >= 0.65 else "medium" if both or sh["edge"] >= L["shape_edge"] else "low",
                    "numbers": {"light_map": sh["light"], "edge_map": sh["edge"]}})

    eye = c.get("eye")
    if eye and eye["apart"] <= L["eye_near"]:
        out.append({"id": "eye_held", "confidence": "high" if eye["apart"] <= 0.05 else "medium",
                    "numbers": {"apart": eye["apart"], "out": eye["out"], "in": eye["in"]}})

    vp = c["vanishing"]
    if vp["apart"] is not None and vp["apart"] <= L["lines_near"]:
        sup = min(vp["out"]["support"], vp["in"]["support"])
        out.append({"id": "lines_held", "confidence": "high" if sup >= 0.55 else "medium",
                    "numbers": {"apart": vp["apart"], "out": vp["out"], "in": vp["in"]}})

    if c["symmetry"]["out"] >= L["symmetry"] and c["symmetry"]["in"] >= L["symmetry"]:
        out.append({"id": "symmetry_held", "confidence": _conf(min(c["symmetry"]["out"], c["symmetry"]["in"]) / L["symmetry"] - 1, True),
                    "numbers": c["symmetry"]})

    so = c["sharp"]["out"]
    if c["speed"]["out"] >= L["whip_speed"] and so is not None and so <= L["whip_sharp"]:
        out.append({"id": "whip", "confidence": _conf(c["speed"]["out"] / L["whip_speed"] - 1, flow_ok),
                    "numbers": {"speed_out": c["speed"]["out"], "sharp_out": so}})

    step = c["light"]["in"] - c["light"]["out"]
    if abs(step) >= L["light_step"]:
        out.append({"id": "smash_light", "confidence": _conf(abs(step) / L["light_step"] - 1, True),
                    "numbers": {"from": c["light"]["out"], "to": c["light"]["in"]}})

    by = c.get("found_by") or {}
    if by.get("kind") == "pass":
        out.append({"id": "covered_join", "confidence": "medium" if by.get("sharp", 1) <= 0.4 else "low",
                    "numbers": {"frames": by["cover"][1] - by["cover"][0], "marks": by["marks"], "sharp": by.get("sharp")}})

    stepped = {"stepped", "stop motion"}
    if (tex_out["kind"] in stepped) != (tex_in["kind"] in stepped) and "flash" not in (tex_out["kind"], tex_in["kind"]):
        out.append({"id": "texture_switch", "confidence": "medium",
                    "numbers": {"from": tex_out["kind"], "to": tex_in["kind"]}})
    return out


WHY = {
    "cut_on_hit": lambda n: f"it lands {abs(n['offset_s']) * 1000:.0f} ms {'after' if n['offset_s'] < 0 else 'before'} a {n['band']}-band hit, so the sound seems to cause it",
    "movement_carried": lambda n: f"the camera is travelling the same way on both sides (agreement {n['cos']:.2f}; {n['speed_out']:.2f} then {n['speed_in']:.2f} frame widths a second), so the eye keeps moving",
    "movement_reversed": lambda n: f"the movement reverses at the cut (agreement {n['cos']:.2f}): a collision, felt as an accent",
    "push_carried": lambda n: f"the push {n['direction']} continues through the cut ({n['zoom_out']:+.2f} then {n['zoom_in']:+.2f} a second), so two places read as one move",
    "same_subject": lambda n: f"it stays on the same subject from a new position (outlines {n['edge_map']:.2f}, colour step {n['colour_step']:.2f}): the viewer moves, the subject does not",
    "graphic_match": lambda n: f"the two frames share a shape (light map {n['light_map']:.2f}, outlines {n['edge_map']:.2f}), so the new picture is first read as the old one changed",
    "eye_held": lambda n: f"attention stays where it was ({n['apart']:.2f} of the frame apart), so the new subject is found at once",
    "lines_held": lambda n: f"the lines of both frames meet at nearly the same point ({n['apart']:.2f} apart), so the eye stays on its track",
    "symmetry_held": lambda n: f"both frames are centred and symmetrical ({n['out']:.2f}, {n['in']:.2f})",
    "whip": lambda n: f"it sits inside a fast smeared move ({n['speed_out']:.1f} frame widths a second, sharpness {n['sharp_out']:.2f} of usual), which hides the join",
    "covered_join": lambda n: f"the frame is covered or smeared for {n['frames']} frames (sharpness {n['sharp']:.2f} of the footage around) and the new shot is there when it clears",
    "smash_light": lambda n: f"the light jumps from {n['from']:.0f} to {n['to']:.0f} (of 255): a hit for the eye",
    "texture_switch": lambda n: f"time changes kind, from {n['from']} to {n['to']}",
}


def why(found: list[dict]) -> str:
    """Why a cut works, from what was measured at it. The reasons are the
    craft argument for each technique; the numbers are the measurements that
    put the cut under that name. What is true of this cut but just as often
    true of two unrelated shots of the same film is said separately: it is
    the film's way of framing, not this cut's doing."""
    if not found:
        return "Nothing measured carries across this cut: it is a plain change of picture."
    own = [WHY[f["id"]](f["numbers"]) for f in found if f["id"] in WHY and not f.get("habit")]
    habit = [WHY[f["id"]](f["numbers"]) for f in found if f["id"] in WHY and f.get("habit")]
    out = ("This cut works because " + "; ".join(own) + ". ") if own else ""
    if habit:
        out += ("Also true here, though no more often at this film's cuts than between its unrelated shots: "
                + "; ".join(habit) + ".")
    return out.strip()


def passes(c: dict) -> set[str]:
    """Which still-frame tests a pair of frames passes: used to ask how often
    two *unrelated* frames of the same film would pass by accident."""
    L = LIMITS
    out = set()
    sh = c["shape"]
    if sh["edge"] >= L["shape_edge"] and c["colour"] < L["same_colour"]:
        out.add("same_subject")
    elif sh["light"] >= L["shape_light"] or sh["edge"] >= L["shape_edge"]:
        out.add("graphic_match")
    if c.get("eye") is not None and c["eye"] <= L["eye_near"]:
        out.add("eye_held")
    if c.get("vp") is not None and c["vp"] <= L["lines_near"]:
        out.add("lines_held")
    if min(c["sym"]) >= L["symmetry"]:
        out.add("symmetry_held")
    if abs(c["step"]) >= L["light_step"]:
        out.add("smash_light")
    vo, vi = c.get("move", ((0, 0), (0, 0)))
    so, si = (vo[0] ** 2 + vo[1] ** 2) ** 0.5, (vi[0] ** 2 + vi[1] ** 2) ** 0.5
    if min(so, si) >= L["carry_speed"]:
        cos = (vo[0] * vi[0] + vo[1] * vi[1]) / (so * si)
        if cos >= L["carry_cos"]:
            out.add("movement_carried")
        elif cos <= -L["carry_cos"]:
            out.add("movement_reversed")
    zo, zi = c.get("zoom", (0, 0))
    if abs(zo) >= L["zoom_rate"] and abs(zi) >= L["zoom_rate"] and zo * zi > 0:
        out.add("push_carried")
    return out
