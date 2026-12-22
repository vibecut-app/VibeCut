"""The study written out for a reader: the shot-by-shot breakdown and the taxonomy.

Words and numbers only. Nothing here quotes or shows the film.
"""

from __future__ import annotations

from .techniques import LIMITS, TAXONOMY


def _mmss(t: float) -> str:
    m = int(t // 60)
    return f"{m}:{t - 60 * m:05.2f}"


def _name(i: str) -> str:
    return TAXONOMY.get(i, {"name": i})["name"]


def _camera(c: dict) -> str:
    w = ", ".join(c["words"])
    extra = []
    if abs(c["pan"]) >= 0.02 or abs(c["tilt"]) >= 0.02:
        extra.append(f"{c['speed']:.2f} w/s")
    if abs(c["zoom"]) >= 0.03:
        extra.append(f"zoom {c['zoom']:+.2f}/s")
    return w + (f" ({', '.join(extra)})" if extra else "")


def _frame(s: dict) -> str:
    c = s["composition"]
    bits = []
    if c["symmetry"] >= 0.5:
        bits.append(f"symmetrical {c['symmetry']:.2f}")
    if c["vanishing"]:
        v = c["vanishing"]
        bits.append(f"lines meet at {v['x']:.2f}, {v['y']:.2f}")
    if s.get("eye"):
        bits.append(f"eye {s['eye']['x']:.2f}, {s['eye']['y']:.2f}")
    return "; ".join(bits) or "-"


def breakdown(study: dict) -> str:
    f = study["film"]; rd = f["read"]
    L = study["rhythm"]["lengths"]
    out: list[str] = []
    out.append(f"# {f.get('title') or f['slug']} — shot-by-shot breakdown\n")
    out.append(f"*{f.get('maker') or ''}. Written by `python -m filmstudy run {f['slug']}` (study version {study['version']}); "
               "edit the notes file, not this page.*\n")
    whole = f.get("whole_seconds") or f.get("file_seconds") or rd["to_s"]
    if rd["to_s"] < whole - 1:
        out.append(f"> **Only {_mmss(0)}–{_mmss(rd['to_s'])} of {_mmss(whole)} was read** "
                   f"({rd['to_s'] / whole:.0%} of the film). Everything below is about that stretch. "
                   "Nothing is said about the rest.\n")
    if study.get("made_of") == "stop motion":
        out.append("> **This film is stop motion nearly throughout, so it is not made of shots.** Most of what is "
                   "listed below as a cut is a larger step of the animation, and photographs that follow one another "
                   "match by construction. Read the shot lengths and the counts against chance as a description of "
                   "the animation, not as choices made at a join; `findings.md` says which joins are real.\n")
    if study["not_read"]:
        out.append("Not read: " + "; ".join(f"{x['what']} ({x['why']})" for x in study["not_read"]) + ".\n")
    out.append("## What each statement rests on\n")
    for k, v in study["evidence"].items():
        out.append(f"- **{k}**: {v}")
    out.append("\nConfidence on a named technique: *high* = the test is passed with room to spare on a reading that "
               "can be trusted there; *medium* = passed; *low* = near the limit, or one side of the cut is a stepped "
               "passage where frame-to-frame movement is a guess. Every limit is a first guess, not yet calibrated.\n")

    out.append("## In numbers\n")
    out.append(f"- {L['shots']} shots in {rd['to_s']:.1f} s: median {L['median_s']:.2f} s, mean {L['mean_s']:.2f} s, "
               f"a tenth under {L['p10_s']:.2f} s, a tenth over {L['p90_s']:.2f} s; shortest {L['shortest_frames']} "
               f"frame(s), longest {L['longest_s']:.2f} s; unevenness {L['unevenness']:.2f}.")
    tk = study["time_kinds"]["seconds"]
    out.append("- Screen time by kind of time: " + ", ".join(f"{k} {v:.1f} s" for k, v in sorted(tk.items(), key=lambda x: -x[1]))
               + ".")
    cl = study["time_kinds"].get("clustering")
    if cl:
        out.append(f"- Stepped and live footage: {cl['switches']} switches where the same shots in random order would give "
                   f"{cl['if_shuffled']} (p of so few {cl['p_fewer']:.3f}); stepped shots come in runs of {cl['stepped_runs']}.")
    fr = study.get("framing")
    if fr:
        out.append(f"- Framing: across {fr['shots']} shots the eye is asked to the same place, {fr['eye_x']:.2f} across and "
                   f"{fr['eye_y']:.2f} down; {fr['within_tenth']:.0%} of shots are within a tenth of the frame of it "
                   f"(typical distance {fr['typical_distance']:.2f}). *apple vision*")
    mo = study.get("motifs")
    if mo:
        th = mo["colour"]
        out.append(f"- Colour: {th['shots_in_threads']} shots sit in threads of three or more sharing an accent colour, against "
                   f"{th['if_shuffled']} if the same shots came in random order (p {th['p']:.3f}). "
                   f"{len(mo['returns'])} shots return to a picture seen earlier.")
    ws = study["rhythm"].get("with_sound")
    if ws and ws.get("lag"):
        g = ws["lag"]
        side = "after" if g["lag_s"] > 0 else "before"
        out.append(f"- Distance from cuts to hits: onset strength around the cuts peaks {abs(g['lag_s']) * 1000:.0f} ms {side} the cut "
                   f"(strength {g['strength']:+.2f} against {g['at_zero']:+.2f} at the cut itself; p {g['p']:.3f} against the same cuts slid to random places).")
    if ws:
        def line(name, r):
            return (f"{name}: {r['share']:.0%} of cuts within 50 ms, {r['chance']:.0%} expected by chance "
                    f"(z {r['z']:+.1f}, p {r['p']:.3f})") if r else f"{name}: too few to test"
        out.append("- Cuts against the sound. " + "; ".join(line(n, ws.get(k)) for n, k in
                   (("any hit", "hits"), ("strong hits", "strong_hits"), ("low hits", "low_hits"), ("the tracked beat", "beats"))) + ".")
        if ws.get("phase"):
            p = ws["phase"]
            out.append(f"- Where cuts sit in the beat ({p['cuts']} cuts, beat {p['period_s']:.3f} s at {ws.get('bpm')} BPM): "
                       + "; ".join(f"{k.replace('_', ' ')} bunching {p[k]['bunching']:.2f} (p {p[k]['p']:.3f}, offset {p[k]['offset_s'] * 1000:+.0f} ms)"
                                   for k in ("beat", "half_beat", "third", "quarter")) + ".")
    out.append("")
    out.append("## Techniques found, and whether they beat chance\n")
    out.append("For the techniques read from single frames, *chance* is how often the end of one shot and the start "
               f"of a shot that does **not** follow it pass the same test ({study['chance']['pairs']} such pairs). A "
               "technique no more common at the real cuts than that is how this film frames its shots in general, "
               "not something done at the cut.\n")
    out.append("| technique | found | high / medium / low | share of cuts | by chance | verdict |")
    out.append("|---|---|---|---|---|---|")
    for k, v in sorted(study["counts"].items(), key=lambda x: -x[1]["n"]):
        if "chance" in v:
            verdict = f"above chance (p {v['p']:.3f})" if v["above_chance"] else f"not above chance (p {v['p']:.2f})"
            out.append(f"| {_name(k)} | {v['n']} | {v['high']} / {v['medium']} / {v['low']} | {v['share']:.0%} | {v['chance']:.0%} | {verdict} |")
        else:
            out.append(f"| {_name(k)} | {v['n']} | {v['high']} / {v['medium']} / {v['low']} | | | counted, no chance rate |")
    out.append("")

    if study.get("notes"):
        out.append("## Looked at by eye\n")
        out.append("Written by the analyst from the film's own frames on contact sheets (evidence: *viewed*). "
                   "These say what is in the picture, which no measurement here can.\n")
        for n in study["notes"]:
            when = f"{_mmss(n['t'])}–{_mmss(n['end'])}" if n.get("end") is not None else _mmss(n["t"])
            out.append(f"- **{when}** {n['text']}")
        out.append("")

    out.append("## Shot by shot\n")
    out.append("Times are from the start of the file. *w/s* = frame widths a second. The cut column is the cut "
               "**into** the shot.\n")
    out.append("| # | at | length | time | camera | frame | heard | cut into it |")
    out.append("|---|---|---|---|---|---|---|---|")
    for s in study["shots"]:
        c = study["cuts"][s["index"] - 1] if s["index"] else None
        cut = "start" if c is None else (", ".join(f"{_name(t['id'])} ({t['confidence']})" for t in c["techniques"]) or "plain cut")
        heard = ", ".join(h["name"].replace("_", " ") for h in (s.get("heard") or [])[:2]) or "-"
        out.append(f"| {s['index']} | {_mmss(s['t'])} | {s['seconds']:.2f} s / {s['frames']} f | {s['time']['kind']} | "
                   f"{_camera(s['camera'])} | {_frame(s)} | {heard} | {cut} |")
    out.append("")

    out.append("## Why the connections work\n")
    out.append("Each cut that carries something, with the measurements that put it under its names. The reason is "
               "the craft argument for the technique; the numbers are what was measured at this cut.\n")
    for c in study["cuts"]:
        if not c["techniques"]:
            continue
        conf = "/".join(sorted({t["confidence"] for t in c["techniques"]}))
        out.append(f"- **{_mmss(c['t'])}** (into shot {c['shot']}; confidence {conf}). {c['why']}")
    out.append("")
    plain = [c for c in study["cuts"] if not c["techniques"]]
    out.append(f"{len(plain)} of {len(study['cuts'])} cuts carry nothing that was measured: "
               + ", ".join(_mmss(c["t"]) for c in plain[:40]) + ("…" if len(plain) > 40 else "") + ".\n")

    found = study["found"]
    if found:
        out.append("## Passages\n")
        for x in found:
            n = x["numbers"]
            if x["id"] == "burst":
                out.append(f"- **{_mmss(x['t'])}** burst: {n['shots']} shots averaging {n['mean_s']:.2f} s.")
            elif x["id"] == "hold":
                out.append(f"- **{_mmss(x['t'])}** held breath: {n['seconds']:.2f} s, {n['times_usual']}× the shots around it.")
            elif x["id"] == "push_chain":
                out.append(f"- **{_mmss(x['t'])}** chain of {n['shots']} pushes {n['direction']} (shots {x['shot']}–{x['last_shot']}; rates {n['rates']}).")
            elif x["id"] == "colour_thread":
                out.append(f"- **{_mmss(x['t'])}** {n['colour']} carried through {n['shots']} of {n['span']} shots (shots {x['shot']}–{x['last_shot']}; {x['confidence']} confidence).")
            elif x["id"] == "photo_burst":
                out.append(f"- **{_mmss(x['t'])}** a barrage of single frames: {n['flickers']} changes of picture in {n['frames']} frames.")
            elif x["id"] == "strobe":
                out.append(f"- **{_mmss(x['t'])}** strobe: {n['frames']} frames of another look inside one shot.")
            elif x["id"] == "speed_change":
                out.append(f"- **{_mmss(x['t'])}** shot {x['shot']}: movement {n['ratio']}× faster {n['faster']} in the shot (low confidence: a ramp or a real change of speed).")
        out.append("")
    return "\n".join(out) + "\n"


def taxonomy() -> str:
    out = ["# Editing techniques found by the film study\n",
           "*Written from `filmstudy/techniques.py`. Each technique is named only where its test holds on a "
           "film's own frames or sound. The limits are first guesses, to be calibrated across the reference films.*\n"]
    for k, t in TAXONOMY.items():
        out.append(f"## {t['name']}\n")
        out.append(f"{t['what']}\n")
        out.append(f"**Why it works.** {t['why']}\n")
        out.append(f"**Named when** {t['test']}.\n")
        out.append(f"**Rests on** {', '.join(t['needs'])}. `{k}`\n")
    out.append("## The limits\n")
    out.append("| limit | value |\n|---|---|")
    for k, v in LIMITS.items():
        out.append(f"| `{k}` | {v} |")
    return "\n".join(out) + "\n"
