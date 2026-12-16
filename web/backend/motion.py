"""Motion designs: editorial graphics drawn over the creator's own frames
(the brief of 2026-12-14: an "AI creative director" for custom, editable
motion graphics; HyperFrames as an optional engine).

A motion design is one more piece of the Graphic animations layer
(graphics.py, piece "motion"): it lives on the board as a graphic, is added,
edited, switched off, removed and undone by the same three ops, hangs off a
shot, a part, the edit or its end, and goes with what it hangs off. What is
new is what it carries:

- `design`: which of the designs below it is (an intro, a scrapbook page...);
- `params`: its editable parameters, checked against the design's schema
  (words, colour, a typeface from the bundled ones, a point on the picture,
  stills from her own clips, a pace);
- `comp`: the source composition built from those parameters -- a plain
  list of layers (words, hairlines, hand-drawn strokes, paper, tape, photos
  of her own footage) each with one entrance from a fixed set of moves. It
  is data, never code: nothing a model or a template writes is ever run.
  One interpreter draws it in the browser for the preview and the export
  (web/frontend/src/motionDraw.ts, through graphicDraw), and hyperframes.py
  compiles the same layers to a sandboxed HTML composition for HeyGen's
  HyperFrames renderer when that is installed.

The taste (the brief: contemporary lifestyle creators, editorial design,
fashion films, visual diaries, indie magazines, handmade texture; never
SaaS motion, corporate explainers, heavy gradients, glow, or the same text
animation everywhere): thin spaced capitals, an italic serif, a typewriter
mono and a pencil hand; hairlines instead of boxes; paper and tape instead
of gradients; entrances that settle (a rise, a wipe, a line drawing
itself), no bounce, no glow. Every number here is a prior.

The director (`suggest`) decides *when* a design fits -- an opening, a real
change of place, a stop with more to show than the cut kept, an arrival
somewhere with a name, an ending -- and leaves the rest of the video alone:
about one design per `PER_S` seconds, never in the first second, never over
a caption or another graphic. With AI agreed, a model only chooses among
those same moments and may only use words the edit or the creator already
gave (`ai_pick`, checked in code).

Changes in plain words (`say`) are read by rules first and become the same
edit_graphic / drop_graphic ops as a click; with AI agreed a model may
answer a sentence the rules can't read, with a patch that is checked
against the design's schema before it becomes an op.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timedelta

VERSION = 1
OPENERS = ("Hook", "Opening", "Coming up")   # parts that are a role in the video, not a stop (scenes.OPENERS)

# --------------------------------------------------------------------------
# typefaces: bundled, openly licensed (web/frontend/public/fonts, NOTICE).
# family / weight / style as the browser names them; `files` for a renderer
# that needs them on disk (hyperframes.py), relative to public/fonts.
# --------------------------------------------------------------------------

FACES: dict[str, dict] = {
    "serif-italic": {"label": "Italic serif", "family": "VC Cormorant Garamond Italic", "weight": 500, "style": "normal",   # the file is italic; fonts.css names it normal
                     "files": ["cormorant-garamond/cormorant-garamond-latin-500-italic.woff2",
                               "cormorant-garamond/cormorant-garamond-latin-ext-500-italic.woff2"]},
    "serif": {"label": "Serif", "family": "VC Playfair Display", "weight": 400, "style": "italic",
              "files": ["playfair-display/playfair-display-latin-400-italic.woff2",
                        "playfair-display/playfair-display-latin-ext-400-italic.woff2"]},
    "sans-light": {"label": "Thin sans", "family": "VC Inter", "weight": 300, "style": "normal",
                   "files": ["inter/inter-latin-300-normal.woff2", "inter/inter-latin-ext-300-normal.woff2"]},
    "sans": {"label": "Spaced sans", "family": "VC Montserrat", "weight": 400, "style": "normal",
             "files": ["montserrat/montserrat-latin-400-normal.woff2", "montserrat/montserrat-latin-ext-400-normal.woff2"]},
    "mono": {"label": "Typewriter", "family": "VC Courier Prime", "weight": 400, "style": "normal",
             "files": ["courier-prime/courier-prime-latin-400-normal.woff2",
                       "courier-prime/courier-prime-latin-ext-400-normal.woff2"]},
    "hand": {"label": "Pencil hand", "family": "VC Reenie Beanie", "weight": 400, "style": "normal",
             "files": ["reenie-beanie/reenie-beanie-latin-400-normal.woff2"]},
    "marker": {"label": "Marker hand", "family": "VC Caveat", "weight": 700, "style": "normal",
               "files": ["caveat/caveat-latin-700-normal.woff2", "caveat/caveat-latin-ext-700-normal.woff2"]},
}

# inks: paper and pencil colours, never neon. Words over footage get the
# interpreter's soft shadow, so a pale ink still reads.
INKS = {"paper": "#f3efe6", "white": "#ffffff", "cream": "#efe3cc", "ink": "#1d1b19", "pencil": "#3a3632",
        "rust": "#b4553a", "blush": "#d9a7a0", "sage": "#a3b59a", "sky": "#a9c3d6", "butter": "#eed58f"}
PAPERS = {"cream": "#f1e9da", "white": "#fbfaf7", "kraft": "#c9ad84"}
PACES = {"slow": 1.3, "as designed": 1.0, "quick": 0.75}

CAPABILITIES = {
    "type": "Titles and type",
    "notes": "Hand-drawn notes",
    "scrapbook": "Scrapbook and magazine",
    "callout": "Callouts",
    "bookend": "Intros and outros",
}
TEXT_MAX = 60
STILLS_MAX = 4


class MotionError(Exception):
    pass


# --------------------------------------------------------------------------
# the designs: what each is, how it hangs, and its editable parameters.
# A parameter's `fresh` = it is a fact of one video (a date, a place, a
# part's name): reused on another video it is filled again from that one.
# Everything else (her own words, colour, face, pace) travels with a saved
# design (resources.py kind "graphic").
# --------------------------------------------------------------------------

def _p(key, kind, label, default=None, **kw) -> dict:
    return {"key": key, "kind": kind, "label": label, "default": default, **kw}


INK = lambda d="paper": _p("ink", "colour", "Colour", INKS[d])           # noqa: E731
PACE = _p("pace", "choice", "Pace", "as designed", options=list(PACES))
FACE = lambda d, opts: _p("face", "choice", "Typeface", d, options=opts)  # noqa: E731

DESIGNS: dict[str, dict] = {
    "issue": {
        "label": "Issue cover", "cap": "type", "hang": "edit", "dur": 4.2,
        "line": "Your video's name set like a magazine cover, the day in small capitals above a hairline",
        "params": [_p("title", "text", "Title", "my day", fresh=True), _p("kicker", "text", "Line above", "", fresh=True),
                   FACE("serif-italic", ["serif-italic", "serif", "sans-light"]), INK(), PACE],
    },
    "credits": {
        "label": "Film credit", "cap": "type", "hang": "part", "dur": 3.6,
        "line": "Thin spaced capitals in the middle of the frame, like a fashion film's credits",
        "params": [_p("line1", "text", "Words", "", fresh=True), _p("line2", "text", "Line under", "", fresh=True), INK("white"), PACE],
    },
    "chapter": {
        "label": "Chapter mark", "cap": "type", "hang": "part", "dur": 3.2,
        "line": "A large italic number and the part's name in spaced capitals, opening a part",
        "params": [_p("number", "text", "Number", "01", fresh=True, max=4), _p("name", "text", "Name", "", fresh=True),
                   FACE("serif-italic", ["serif-italic", "serif"]), INK(), PACE],
    },
    "arrow": {
        "label": "Arrow and a note", "cap": "notes", "hang": "shot", "dur": 3.2,
        "line": "A pencil arrow draws itself to a spot, with your words beside it",
        "params": [_p("words", "text", "Words", ""), _p("point", "point", "Points at", {"x": 0.5, "y": 0.45}),
                   FACE("hand", ["hand", "marker"]), INK(), PACE],
    },
    "doodle": {
        "label": "Doodle", "cap": "notes", "hang": "shot", "dur": 3.0,
        "line": "A hand-drawn underline, circle, stars, heart or shine around a spot",
        "params": [_p("kind", "choice", "Drawing", "circle", options=["circle", "underline", "stars", "heart", "shine", "squiggle"]),
                   _p("point", "point", "Around", {"x": 0.5, "y": 0.5}), INK(), PACE],
    },
    "scrapbook": {
        "label": "Scrapbook page", "cap": "scrapbook", "hang": "shot", "dur": 4.6,
        "line": "Two or three of your own frames taped down like prints, with a pencil note",
        "params": [_p("stills", "stills", "Photos", [], fresh=True), _p("label", "text", "Note", "", fresh=True),
                   _p("paper", "choice", "Border", "white", options=list(PAPERS)), INK(), PACE],
    },
    "contact": {
        "label": "Contact sheet", "cap": "scrapbook", "hang": "shot", "dur": 4.2,
        "line": "A strip of your frames between hairlines, numbered like a contact sheet",
        "params": [_p("stills", "stills", "Photos", [], fresh=True), _p("label", "text", "Caption", "", fresh=True),
                   INK(), PACE],
    },
    "place": {
        "label": "Place callout", "cap": "callout", "hang": "shot", "dur": 3.4,
        "line": "A dot, a hairline, and where and when this was filmed",
        "params": [_p("place", "text", "Place", "", fresh=True), _p("when", "text", "Time", "", fresh=True),
                   _p("point", "point", "Dot at", {"x": 0.32, "y": 0.4}), INK(), PACE],
    },
    "margin": {
        "label": "Margin note", "cap": "callout", "hang": "shot", "dur": 3.2,
        "line": "A small figure number and a line in italic, like a magazine's picture caption",
        "params": [_p("label", "text", "Number", "fig. 01", fresh=True, max=12), _p("words", "text", "Words", ""),
                   INK(), PACE],
    },
    "intro": {
        "label": "Diary intro", "cap": "bookend", "hang": "edit", "dur": 4.2,
        "line": "Your diary's name, the entry and the day, with crop marks at the corners",
        "params": [_p("name", "text", "Name", "my diary"), _p("entry", "text", "Entry", "", fresh=True),
                   _p("place", "text", "Place", "", fresh=True), FACE("serif-italic", ["serif-italic", "serif", "sans-light"]),
                   INK(), PACE],
    },
    "outro": {
        "label": "Sign-off", "cap": "bookend", "hang": "end", "dur": 3.2,
        "line": "Your sign-off in pencil, then a small 'fin.' and the day",
        "params": [_p("line", "text", "Sign-off", ""), _p("small", "text", "Small line", "fin."),
                   _p("date", "text", "Date", "", fresh=True), FACE("hand", ["hand", "marker", "serif-italic"]), INK(), PACE],
    },
}
ORDER = ["intro", "issue", "credits", "chapter", "arrow", "doodle", "scrapbook", "contact", "place", "margin", "outro"]


def label(design: str | None) -> str:
    return DESIGNS.get(design or "", {}).get("label", "motion design")


def schema(design: str) -> dict[str, dict]:
    return {p["key"]: p for p in DESIGNS[design]["params"]}


# --------------------------------------------------------------------------
# parameters: checked against the schema (the only way a value reaches a
# composition), so a model's answer and a click are held to the same rules
# --------------------------------------------------------------------------

def _hex(v) -> str | None:
    if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v.strip()):
        return v.strip().lower()
    return None


def clean_param(design: str, key: str, v):
    sc = schema(design).get(key)
    if sc is None:
        raise MotionError(f"a {label(design).lower()} has no {key!r}")
    kind = sc["kind"]
    if kind == "text":
        if v is None:
            v = ""
        if not isinstance(v, str):
            raise MotionError(f"{sc['label']} must be words")
        v = re.sub(r"\s+", " ", v).strip()
        return v[: sc.get("max", TEXT_MAX)]
    if kind == "colour":
        h = INKS.get(v) if isinstance(v, str) and v in INKS else _hex(v)
        if not h:
            raise MotionError("a colour is like #f3efe6")
        return h
    if kind == "choice":
        if v not in sc["options"]:
            raise MotionError(f"{sc['label']} is one of {', '.join(sc['options'])}")
        return v
    if kind == "point":
        try:
            x, y = float(v["x"]), float(v["y"])
        except (TypeError, KeyError, ValueError) as e:
            raise MotionError("a point is {x, y} on the picture, 0 to 1") from e
        return {"x": round(min(0.95, max(0.05, x)), 4), "y": round(min(0.95, max(0.05, y)), 4)}
    if kind == "stills":
        if not isinstance(v, list):
            raise MotionError("photos are a list of {clip, t}")
        out = []
        for s in v[:STILLS_MAX]:
            try:
                cid, t = str(s["clip"]), float(s["t"])
            except (TypeError, KeyError, ValueError) as e:
                raise MotionError("a photo is {clip, t}: a moment of one of your clips") from e
            if not re.fullmatch(r"[0-9a-zA-Z_-]{4,40}", cid):
                raise MotionError("a photo names one of your clips")
            a = s.get("a", 1.0)
            out.append({"clip": cid, "t": round(max(0.0, t), 3),
                        "a": round(min(2.4, max(0.4, float(a or 1.0))), 4)})
        return out
    raise MotionError(f"unknown parameter kind {kind}")


def clean_params(design: str, patch: dict, base: dict | None = None) -> dict:
    if design not in DESIGNS:
        raise MotionError(f"unknown design {design!r}")
    if not isinstance(patch, dict):
        raise MotionError("params are {name: value}")
    out = {p["key"]: p["default"] for p in DESIGNS[design]["params"]}
    if base:
        out.update({k: v for k, v in base.items() if k in out})
    for k, v in patch.items():
        out[k] = clean_param(design, k, v)
    if DESIGNS[design]["cap"] == "scrapbook" and len(out.get("stills") or []) < (2 if design == "scrapbook" else 3):
        raise MotionError(f"a {label(design).lower()} needs {'two' if design == 'scrapbook' else 'three'} or more of your frames")
    return out


def switch_design(old: str, new: str, params: dict) -> dict:
    """Another design, keeping what still applies (her words, colour, pace)."""
    if new not in DESIGNS:
        raise MotionError(f"unknown design {new!r}")
    keep = {}
    sc = schema(new)
    for k, v in params.items():
        if k in sc:
            try:
                keep[k] = clean_param(new, k, v)
            except MotionError:
                pass
    # words move across by their role when the names differ
    words = [params.get(k) for k in ("title", "name", "line1", "words", "line", "label", "place") if params.get(k)]
    for k in ("title", "name", "line1", "words", "line"):
        if k in sc and not keep.get(k) and words:
            keep[k] = clean_param(new, k, words[0])
            break
    return clean_params(new, keep)


# --------------------------------------------------------------------------
# the composition: layers in units of the frame's short side `u`, placed
# from an anchor point on the frame (`at`, 0..1 of width and height); the
# interpreter keeps the whole block inside the safe area. Times are seconds
# from the graphic's start; `pace` has already been applied.
# --------------------------------------------------------------------------

def _rng(seed: str):
    h = int(hashlib.sha1(seed.encode()).hexdigest()[:8], 16)

    def nxt() -> float:
        nonlocal h
        h = (h * 1103515245 + 12345) & 0x7FFFFFFF
        return h / 0x7FFFFFFF
    return nxt


def _ease(move: str, at: float, dur: float, k: float) -> dict:
    return {"move": move, "at": round(at * k, 3), "dur": round(dur * k, 3)}


def _hand(pts: list[tuple[float, float]], seed: str, wob: float = 0.006) -> list[list[float]]:
    """A line as a hand draws it: a little off at every point, never ruled."""
    r = _rng(seed)
    return [[round(x + (r() - 0.5) * wob, 4), round(y + (r() - 0.5) * wob, 4)] for x, y in pts]


def _ellipse(rx: float, ry: float, seed: str, turns: float = 1.12, n: int = 34) -> list[tuple[float, float]]:
    r = _rng(seed)
    a0 = -2.2 + r() * 0.4
    out = []
    for i in range(n + 1):
        a = a0 + (i / n) * turns * 2 * math.pi
        k = 1 + (i / n) * 0.08   # the pen drifts outwards as it closes the loop
        out.append((math.cos(a) * rx * k, math.sin(a) * ry * k))
    return out


def build(design: str, params: dict, seed: str = "") -> dict:
    """params (already clean) -> the composition the interpreter draws."""
    p = params
    k = PACES.get(p.get("pace") or "as designed", 1.0)
    ink = p.get("ink") or INKS["paper"]
    face = p.get("face")
    L: list[dict] = []
    at, align = {"x": 0.5, "y": 0.5}, "center"

    def text(s, f, size, x, y, move="rise", t0=0.0, d=0.8, **kw):
        if s:
            L.append({"t": "text", "text": s, "face": f, "size": size, "x": x, "y": y, "ink": kw.pop("ink", ink),
                      "in": _ease(move, t0, d, k), **kw})

    if design == "issue":
        at, align = {"x": 0.08, "y": 0.74}, "left"
        text(p["kicker"], "sans", 0.024, 0, -0.135, "fade", 0.15, 0.7, track=0.38, case="upper", align="left")
        L.append({"t": "line", "x1": 0, "y1": -0.108, "x2": 0.52, "y2": -0.108, "w": 0.0032, "ink": ink, "in": _ease("draw", 0.35, 0.9, k)})
        text(p["title"], face or "serif-italic", 0.115, 0, 0.0, "wipe", 0.55, 1.1, align="left", case="lower")
    elif design == "credits":
        text(p["line1"], "sans-light", 0.036, 0, -0.012, "fade", 0.2, 1.1, track=0.52, case="upper", align="center")
        text(p["line2"], "serif-italic", 0.04, 0, 0.055, "fade", 0.95, 0.9, align="center")
    elif design == "chapter":
        at, align = {"x": 0.08, "y": 0.2}, "left"
        text(p["number"], face or "serif-italic", 0.17, 0, 0, "rise", 0.1, 0.9, align="left")
        L.append({"t": "line", "x1": 0.2, "y1": -0.055, "x2": 0.2, "y2": 0.04, "w": 0.003, "ink": ink, "in": _ease("draw", 0.45, 0.55, k)})
        text(p["name"], "sans", 0.026, 0.23, -0.005, "wipe", 0.7, 0.9, track=0.32, case="upper", align="left")
    elif design == "arrow":
        pt = p.get("point") or {"x": 0.5, "y": 0.45}
        at, align = dict(pt), "point"
        sx = -1 if pt["x"] > 0.5 else 1          # the note sits on the side with more room
        sy = 1 if pt["y"] < 0.45 else -1
        start = (0.26 * sx, 0.2 * sy)
        ctrl = (0.2 * sx, 0.02 * sy)
        pts = [((1 - u) ** 2 * start[0] + 2 * (1 - u) * u * ctrl[0] + u * u * 0.035 * sx,
                (1 - u) ** 2 * start[1] + 2 * (1 - u) * u * ctrl[1] + u * u * 0.03 * sy) for u in (i / 14 for i in range(15))]
        L.append({"t": "stroke", "pts": _hand(pts, seed + "a"), "w": 0.0065, "ink": ink, "head": True,
                  "in": _ease("draw", 0.15, 0.75, k)})
        text(p["words"], face or "hand", 0.066, start[0] + 0.02 * sx, start[1] + 0.05 * sy, "type", 0.8, 0.7,
             align="left" if sx > 0 else "right", rotate=-3 * sx)
    elif design == "doodle":
        pt = p.get("point") or {"x": 0.5, "y": 0.5}
        at, align = dict(pt), "point"
        kind = p.get("kind") or "circle"
        strokes: list[list[tuple[float, float]]] = []
        if kind == "circle":
            strokes = [_ellipse(0.2, 0.13, seed)]
        elif kind == "underline":
            strokes = [[(-0.2 + i * 0.4 / 12, 0.02 * math.sin(i * 0.9)) for i in range(13)],
                       [(-0.16 + i * 0.34 / 10, 0.035 + 0.012 * math.sin(i * 1.1 + 1)) for i in range(11)]]
        elif kind == "stars":
            for j, (cx, cy, s) in enumerate([(-0.17, -0.1, 0.04), (0.16, -0.13, 0.03), (0.19, 0.09, 0.022)]):
                pts = []
                for i in range(11):
                    a = -math.pi / 2 + i * math.pi * 4 / 5
                    pts.append((cx + math.cos(a) * s, cy + math.sin(a) * s))
                strokes.append(pts)
        elif kind == "heart":
            pts = []
            for i in range(41):
                a = i / 40 * 2 * math.pi
                x = 16 * math.sin(a) ** 3
                y = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))
                pts.append((x * 0.0085, y * 0.0085))
            strokes = [pts]
        elif kind == "shine":
            for j in range(5):
                a = -math.pi * (0.15 + j * 0.175)
                strokes.append([(math.cos(a) * 0.12, math.sin(a) * 0.12), (math.cos(a) * 0.18, math.sin(a) * 0.18)])
        else:   # squiggle
            strokes = [[(-0.2 + i * 0.4 / 24, 0.03 * math.sin(i * 1.3)) for i in range(25)]]
        for j, s in enumerate(strokes):
            L.append({"t": "stroke", "pts": _hand(s, f"{seed}d{j}", 0.005), "w": 0.0058, "ink": ink, "head": False,
                      "in": _ease("draw", 0.1 + j * 0.12, 0.6 if kind != "circle" else 0.8, k)})
    elif design == "scrapbook":
        at, align = {"x": 0.5, "y": 0.47}, "center"
        paper = PAPERS.get(p.get("paper") or "white", PAPERS["white"])
        ss = p["stills"][:3]
        r = _rng(seed + "s")
        n = len(ss)
        spots = {2: [(-0.13, -0.02, -5.5), (0.14, 0.05, 4.0)],
                 3: [(-0.2, -0.04, -6.0), (0.02, 0.06, 2.5), (0.22, -0.03, 6.5)]}[min(3, max(2, n))]
        for i, (s, (x, y, rot)) in enumerate(zip(ss, spots)):
            w = 0.27 if n == 3 else 0.33
            h = w / s.get("a", 1.0)
            h = min(h, 0.46)
            w = h * s.get("a", 1.0)
            L.append({"t": "photo", "still": {"clip": s["clip"], "t": s["t"]}, "x": x, "y": y, "w": round(w, 4), "h": round(h, 4),
                      "rotate": round(rot + (r() - 0.5) * 2, 2), "border": 0.012, "foot": 0.035, "paper": paper,
                      "in": _ease("drop", 0.15 + i * 0.35, 0.65, k)})
            L.append({"t": "rect", "x": x + (r() - 0.5) * 0.04, "y": y - h / 2 - 0.006, "w": 0.09, "h": 0.026,
                      "rotate": round(rot * 0.6 + (r() - 0.5) * 16, 2), "fill": "#efe6cf", "op": 0.78, "tex": "tape",
                      "in": _ease("fade", 0.45 + i * 0.35, 0.3, k)})
        foot = max(l["y"] + l["h"] / 2 + l["foot"] for l in L if l["t"] == "photo")   # under the prints, never on one
        # written on the footage under the prints, so light with the soft
        # shadow every word on a picture gets (grey pencil vanished on dark shots)
        text(p["label"], "hand", 0.07, 0.02, round(foot + 0.06, 4), "type", 0.4 + n * 0.35, 0.8, align="center", rotate=-2)
    elif design == "contact":
        at, align = {"x": 0.5, "y": 0.76}, "center"
        ss = p["stills"][:4]
        n = len(ss)
        h = 0.17
        ws = [min(0.24, h * s.get("a", 1.0)) for s in ss]
        gap = 0.012
        total = sum(ws) + gap * (n - 1)
        x = -total / 2
        L.append({"t": "line", "x1": -total / 2 - 0.02, "y1": -h / 2 - 0.022, "x2": total / 2 + 0.02, "y2": -h / 2 - 0.022,
                  "w": 0.0026, "ink": ink, "in": _ease("draw", 0.05, 0.7, k)})
        for i, (s, w) in enumerate(zip(ss, ws)):
            L.append({"t": "photo", "still": {"clip": s["clip"], "t": s["t"]}, "x": round(x + w / 2, 4), "y": 0, "w": round(w, 4),
                      "h": h, "rotate": 0, "border": 0, "in": _ease("wipe", 0.3 + i * 0.22, 0.5, k)})
            text(f"{i + 1:02d}", "mono", 0.019, round(x + 0.004, 4), h / 2 + 0.03, "fade", 0.45 + i * 0.22, 0.4, align="left")
            x += w + gap
        L.append({"t": "line", "x1": -total / 2 - 0.02, "y1": h / 2 + 0.058, "x2": total / 2 + 0.02, "y2": h / 2 + 0.058,
                  "w": 0.0026, "ink": ink, "in": _ease("draw", 0.3, 0.7, k)})
        text(p["label"], "sans", 0.021, round(total / 2 + 0.02, 4), h / 2 + 0.03, "fade", 0.9, 0.6,
             track=0.3, case="upper", align="right")
    elif design == "place":
        pt = p.get("point") or {"x": 0.32, "y": 0.4}
        at, align = dict(pt), "point"
        sx = -1 if pt["x"] > 0.6 else 1
        L.append({"t": "dot", "x": 0, "y": 0, "r": 0.011, "ink": ink, "in": _ease("stamp", 0.05, 0.35, k)})
        L.append({"t": "stroke", "pts": [[0, 0], [0.09 * sx, -0.09], [0.36 * sx, -0.09]], "w": 0.0028, "ink": ink, "head": False,
                  "in": _ease("draw", 0.3, 0.7, k)})
        text(p["place"], "serif-italic", 0.056, 0.1 * sx, -0.115, "rise", 0.75, 0.7, align="left" if sx > 0 else "right")
        text(p["when"], "mono", 0.022, 0.1 * sx, -0.06, "type", 1.0, 0.6, align="left" if sx > 0 else "right")
    elif design == "margin":
        at, align = {"x": 0.08, "y": 0.84}, "left"
        text(p["label"], "mono", 0.02, 0, -0.045, "type", 0.1, 0.5, align="left")
        L.append({"t": "line", "x1": 0, "y1": -0.028, "x2": 0.1, "y2": -0.028, "w": 0.0026, "ink": ink, "in": _ease("draw", 0.3, 0.5, k)})
        text(p["words"], "serif-italic", 0.046, 0, 0.012, "rise", 0.5, 0.7, align="left")
    elif design == "intro":
        at, align = {"x": 0.5, "y": 0.47}, "center"
        for j, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
            x0, y0 = 0.33 * sx, 0.17 * sy
            L.append({"t": "stroke", "pts": [[x0, y0 - 0.045 * sy], [x0, y0], [x0 - 0.045 * sx, y0]], "w": 0.003, "ink": ink,
                      "head": False, "in": _ease("draw", 0.05 + j * 0.06, 0.5, k)})
        text(p["entry"], "mono", 0.022, 0, -0.095, "type", 0.3, 0.7, align="center", case="upper")
        text(p["name"], face or "serif-italic", 0.1, 0, 0.0, "rise", 0.55, 1.0, align="center")
        L.append({"t": "line", "x1": -0.06, "y1": 0.05, "x2": 0.06, "y2": 0.05, "w": 0.0028, "ink": ink, "in": _ease("draw", 1.0, 0.6, k)})
        text(p["place"], "sans", 0.022, 0, 0.095, "fade", 1.25, 0.7, track=0.4, case="upper", align="center")
    elif design == "outro":
        at, align = {"x": 0.5, "y": 0.64}, "center"
        text(p["line"], face or "hand", 0.085, 0, 0, "type", 0.1, 1.0, align="center", rotate=-2)
        text(p["small"], "serif-italic", 0.05, 0, 0.085 if p["line"] else 0, "fade", 0.9 if p["line"] else 0.2, 0.7, align="center")
        text(p["date"], "mono", 0.019, 0, 0.14 if p["line"] else 0.06, "fade", 1.2 if p["line"] else 0.5, 0.6, align="center",
             case="upper", track=0.2)
    else:
        raise MotionError(f"unknown design {design!r}")
    return {"v": VERSION, "design": design, "at": at, "align": align, "out": round(0.5 * k, 3), "layers": _tidy(L)}


def _tidy(x):
    """Numbers to 4 places, so the same design is the same bytes (its hash)."""
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, list):
        return [_tidy(v) for v in x]
    if isinstance(x, dict):
        return {k: _tidy(v) for k, v in x.items()}
    return x


def comp_hash(comp: dict) -> str:
    return hashlib.sha1(json.dumps(comp, sort_keys=True).encode()).hexdigest()[:16]


# --------------------------------------------------------------------------
# on the board (called from graphics.py, inside board.apply)
# --------------------------------------------------------------------------

def dress(g: dict, design: str, params: dict, seed: str) -> None:
    """Put a design and its params on graphic `g`, and its composition."""
    clean = clean_params(design, params)
    g["design"], g["params"], g["comp"] = design, clean, build(design, clean, seed)


def edit(g: dict, op: dict) -> bool:
    """edit_graphic on a motion design: `design` swaps it, `params` patches it."""
    if "design" not in op and "params" not in op:
        return False
    design = op.get("design") or g["design"]
    base = switch_design(g["design"], design, g["params"]) if design != g["design"] else g["params"]
    clean = clean_params(design, op.get("params") or {}, base)
    if design == g["design"] and clean == g["params"]:
        return False
    g["design"], g["params"], g["comp"] = design, clean, build(design, clean, g["id"])
    return True


def changed(old: dict, new: dict) -> list[str]:
    """What a person would say changed, for the turn's line."""
    if old.get("design") != new.get("design"):
        return ["design"]
    out = []
    a, b = old.get("params") or {}, new.get("params") or {}
    sc = schema(new["design"]) if new.get("design") in DESIGNS else {}
    for key in sc:
        if a.get(key) != b.get(key):
            out.append({"text": "words", "colour": "colour", "choice": key if key != "face" else "typeface",
                        "point": "spot", "stills": "photos"}.get(sc[key]["kind"], key))
    seen, uniq = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq


# --------------------------------------------------------------------------
# what the edit knows: a design's parameters filled from the video, never
# made up (graphics.words' rule)
# --------------------------------------------------------------------------

def _clip_of(cat, e: dict) -> tuple[str | None, object]:
    s = cat.shots.get((e.get("id") or "").split("~")[0]) if e.get("id") and not e.get("gap") else None
    return (s.clip_id if s else None), s


def _aspect(clips: dict | None, cid: str) -> float:
    c = (clips or {}).get(cid) or {}
    try:
        w, h = float(c.get("width") or 0), float(c.get("height") or 0)
        rot = abs(int(float(c.get("rotation") or 0))) % 180
        if w > 0 and h > 0:
            return h / w if rot == 90 else w / h
    except (TypeError, ValueError):
        pass
    return 9 / 16


def stills_for(board: dict, cat, t: float, clips: dict | None = None, n: int = 3) -> list[dict]:
    """Frames for a scrapbook at `t`: the middle of other clips of the part
    under it, one a clip, the ones the cut shows least first -- a stop with
    more than the cut kept. Her own frames, never anything else."""
    from . import graphics
    here = graphics._at(board, t)
    if not here:
        return []
    bt, cur = here[0], here[1]
    cur_clip, _ = _clip_of(cat, cur)
    seen, out = {cur_clip}, []
    for e in bt["shots"]:
        cid, s = _clip_of(cat, e)
        if not cid or cid in seen:
            continue
        seen.add(cid)
        out.append({"clip": cid, "t": round((e["start"] + e["end"]) / 2, 3), "a": round(_aspect(clips, cid), 4),
                    "_q": float(getattr(s, "quality", 0.0) or 0.0)})
    out.sort(key=lambda x: -x["_q"])
    return [{k: v for k, v in x.items() if k != "_q"} for x in out[:n]]


def chapter_number(board: dict, beat_id: str) -> int:
    """Which chapter of the day a part is: the opener isn't one, and parts
    in a row under the same name are one chapter (a Make can cut a long stop
    into several parts that all read "Morning")."""
    n, prev = 0, None
    for b in board.get("beats", []):
        title = b.get("title") or ""
        if title not in OPENERS and (title != prev or not title):
            n += 1
        prev = title
        if b["id"] == beat_id:
            return max(n, 1)
    return max(n, 1)


def fill(design: str, board: dict, cat, t: float, name: str = "", found: dict | None = None,
         clips: dict | None = None, mine: dict | None = None) -> dict:
    """The parameters a design starts with at `t`, from what the edit knows.
    `mine`: her own saved parameters (a saved intro or sign-off): kept,
    except the facts of one video, which are filled again here."""
    from . import graphics
    from . import places as pl
    here = graphics._at(board, t)
    bt, e = (here[0], here[1]) if here else (None, None)
    w = graphics._when(cat, e) if e else None
    gps = graphics._gps(cat, e) if e else None
    place = pl.name_at(gps, found) if gps and found else None
    days = graphics._days(cat, board)
    ws = sorted(x for x in (graphics._when(cat, e2) for _, e2, _, _ in graphics._entries(board)) if x)
    first_place = next((s["name"] for s in graphics.stops(board, cat, found) if s["name"]), None) if found else None
    idx = chapter_number(board, bt["id"]) if bt else 1
    plain_name = "" if (not name or name == "New video" or re.match(r"^Project \d+$", name)) else name
    v: dict = {}
    if design == "issue":
        v = {"title": (plain_name or (bt["title"] if bt else "") or "my day").lower(),
             "kicker": " · ".join(x for x in (f"{ws[0]:%A}" if ws else "", days) if x)}
    elif design == "credits":
        v = {"line1": (bt["title"] if bt else "") or (place or ""), "line2": place if place and bt and place != bt["title"] else ""}
    elif design == "chapter":
        v = {"number": f"{idx:02d}", "name": (bt["title"] if bt else "")}
    elif design == "place":
        v = {"place": place or (bt["title"] if bt else ""), "when": _clock(w) if w else ""}
    elif design == "margin":
        v = {"label": f"fig. {idx:02d}"}
    elif design in ("scrapbook", "contact"):
        v = {"stills": stills_for(board, cat, t, clips, 3 if design == "scrapbook" else 4),
             "label": (place or (bt["title"] if bt else "") or "").lower() if design == "scrapbook" else (place or (bt["title"] if bt else ""))}
    elif design == "intro":
        v = {"entry": f"{ws[0]:%b %d}".upper() if ws else "", "place": first_place or "",
             "name": (plain_name or "my diary").lower()}
    elif design == "outro":
        v = {"date": (f"{ws[-1]:%b %d %Y}" if ws else "")}
    if mine:
        sc = schema(design)
        for k2, val in mine.items():
            if k2 in sc and not sc[k2].get("fresh"):
                v[k2] = val
    return v


def _clock(w: datetime) -> str:
    h = w.hour % 12 or 12
    return f"{h}:{w.minute:02d} {'am' if w.hour < 12 else 'pm'}"


# --------------------------------------------------------------------------
# the director: when a design fits, and which. Rules first; every number a
# prior.
# --------------------------------------------------------------------------

MIN_LEN_S = 12.0     # shorter than this, graphics crowd the video
PER_S = 18.0         # about one design per this many seconds
MAX_PICKS = 5
FIRST_S = 1.2        # never in the first second
INTRO_BY_S = 12.0    # an opening that can't be over by then isn't an opening (CLAUDE.team: no title in the first second)
GAP_S = 5.0          # between one design and the next
PAD_S = 0.3          # clear of a caption or another graphic by this much
HELD_S = 2.5         # a shot held this long can carry a note
SMALL_FACE = 0.05    # a face under this share of the picture is a person in the scene, not a selfie
CHAPTER_GAP_H = 1.0  # a part this much later than the one before is a real change of scene
CHAPTER_ROOM_S = 1.5 # a chapter mark needs its stretch to last this much past its own length
SCRAP_PAST_S = 1.0   # a scrapbook page starts in a held shot and may run this far past its length
SPOTS = (0.27, 0.62) # where a page may move to keep off a face: as high and as low as a vertical
                     # frame's safe area lets a page sit (overlayDraw.safe: 9% top, 20% bottom)
SPOT_HALF = 0.17     # about half a page's height on a vertical frame
FACE_OK = 0.001      # a page may touch this much face (a share of the frame's area), no more
SCRAP_CLIPS = 3      # a stop with this many clips has more to show than the cut kept


def _busy(board: dict) -> list[tuple[float, float]]:
    from . import overlays as ov
    out = [(o["start"] - PAD_S, o["shown_end"] + PAD_S) for o in ov.resolve(board)]
    out += [(g["start"] - PAD_S, g["shown_end"] + PAD_S) for g in ov.resolve(board, board.get("graphics", []))
            if not g.get("off")]
    return out


def _free(a: float, z: float, busy: list[tuple[float, float]]) -> bool:
    return all(z <= b0 or a >= b1 for b0, b1 in busy)


def _first_free(a: float, z_max: float, dur: float, busy: list[tuple[float, float]], step: float = 0.25) -> float | None:
    t = max(a, FIRST_S)
    while t + dur <= z_max + 1e-6:
        if _free(t, t + dur, busy):
            return t
        t += step
    return None


def _faces(cid: str) -> list:
    from .indexer import clip_dir
    try:
        return json.loads((clip_dir(cid) / "faceboxes.json").read_text())
    except (OSError, ValueError):
        return []


def _person_at(clips: dict | None, cid: str, src_t: float) -> dict | None:
    """Where one small person stands in a frame (the face box of the sample
    nearest `src_t`), or None: a single person in the scene, not a selfie."""
    c = (clips or {}).get(cid) or {}
    times = (c.get("samples") or {}).get("times") or []
    faces = _faces(cid)
    if not times or len(faces) != len(times):
        return None
    i = min(range(len(times)), key=lambda j: abs(times[j] - src_t))
    fs = faces[i]
    if len(fs) != 1:
        return None
    b = fs[0]
    if b[2] * b[3] > SMALL_FACE:
        return None
    # Vision's boxes are bottom-left; the arrow points at the head's top edge
    return {"x": round(b[0] + b[2] / 2, 4), "y": round(max(0.06, 1 - (b[1] + b[3]) - 0.02), 4)}


def faces_over(board: dict, cat, clips: dict | None, a: float, z: float) -> list[tuple[float, float, float, float]]:
    """Every face on screen between `a` and `z`, as boxes on the frame
    (left, top, right, bottom, 0..1): the sample nearest the middle of each
    shot's stretch. A turned shot's boxes would be in the wrong place: left out."""
    from . import graphics
    out = []
    for _, e, a0, z0 in graphics._entries(board):
        lo, hi = max(a, a0), min(z, z0)
        if hi <= lo or e.get("gap") or e.get("rotate"):
            continue
        cid, _ = _clip_of(cat, e)
        c = (clips or {}).get(cid) or {}
        times = (c.get("samples") or {}).get("times") or []
        faces = _faces(cid) if cid else []
        if not times or len(faces) != len(times):
            continue
        src = e["start"] + ((lo + hi) / 2 - a0) * float(e.get("speed") or 1.0)
        i = min(range(len(times)), key=lambda j: abs(times[j] - src))
        for b in faces[i]:
            x0 = 1 - b[0] - b[2] if e.get("mirror") else b[0]
            out.append((x0, 1 - b[1] - b[3], x0 + b[2], 1 - b[1]))   # Vision's boxes are bottom-left
    return out


def clear_spot(faces: list, home: float, half: float = SPOT_HALF) -> tuple[float | None, float]:
    """Where a block `2 * half` tall covers the least face, of its own spot
    and the top and bottom of the frame, and how much face it still covers
    there. None = its own spot is as good."""
    def cost(y: float) -> float:
        return sum(max(0.0, min(y + half, b) - max(y - half, t)) * (r - l) for l, t, r, b in faces)
    best = min((home, *SPOTS), key=lambda y: (round(cost(y), 4), y != home))
    if best == home or cost(best) >= cost(home) - 1e-4:
        return None, cost(home)
    return best, cost(best)


MOVABLE = ("scrapbook", "contact")   # a page of prints or a strip: where it sits is free; the rest have a place in the design


def spot_for(design: str, board: dict, cat, clips: dict | None, t: float, dur: float | None = None) -> tuple[dict | None, float]:
    """Where a page of prints goes so it keeps off the faces on screen while
    it shows (None = where the design puts it), and how much face it still
    covers there."""
    if design not in MOVABLE:
        return None, 0.0
    home = {"scrapbook": 0.47, "contact": 0.76}[design]
    y, covers = clear_spot(faces_over(board, cat, clips, t, t + (dur or DESIGNS[design]["dur"])), home)
    return ({"x": 0.5, "y": y, "scale": 1.0} if y is not None else None), covers


def candidates(board: dict, cat, name: str = "", found: dict | None = None, clips: dict | None = None,
               mine: dict | None = None, quiet_end: bool = False) -> list[dict]:
    """Every moment a design would fit, best first, with why in plain words.
    `mine`: {design: params} of her own saved intro / sign-off."""
    from . import graphics
    es = graphics._entries(board)
    if not es:
        return []
    total = es[-1][3]
    busy = _busy(board)
    out: list[dict] = []
    beats = board.get("beats", [])
    spans = {}
    for bt, e, a, z in es:
        s = spans.setdefault(bt["id"], [a, z, bt])
        s[1] = z
    from . import overlays as ov
    titles = [o for o in ov.resolve(board) if o.get("kind") in ("title", "heading") and o["start"] < 5.0]

    def add(design, t, dur, why, rank, anchor=None, extra=None, place=None):
        if t is None:
            return False
        params = fill(design, board, cat, t, name, found, clips, (mine or {}).get(design))
        params.update(extra or {})
        try:
            params = clean_params(design, params)
        except MotionError:
            return False
        out.append({"design": design, "start": round(t, 3), "dur": round(dur, 2), "why": why, "rank": rank,
                    "params": params, **({"anchor": anchor} if anchor else {}), **({"place": place} if place else {})})
        return True

    # an opening: her name for the diary over the first shots, unless the
    # video already opens on a title of its own
    if total >= 20 and not titles:
        d = DESIGNS["intro"]["dur"]
        t = _first_free(FIRST_S, min(total * 0.3, INTRO_BY_S), d, busy)
        add("intro", t, d, "The opening: the day's name, set quietly before the story starts", 10)
    # an ending: a sign-off over the last seconds
    if total >= 20 and not quiet_end:
        d = min(DESIGNS["outro"]["dur"], es[-1][3] - es[-1][2] + 1.5)
        t = total - d
        if t > FIRST_S and _free(t, total, busy):
            add("outro", t, d, "The ending: a sign-off, so the video lands instead of stopping", 9,
                anchor={"to": "end"})
    # a real change of scene: a later part much later in the day, or another day
    # (a chapter title only where the name changes: a third "Morning" in a
    # row opens nothing new, and the opener is a role, not a chapter)
    # how long each run of parts under one name lasts: a long stop that a
    # Make cut into a few short parts is still one stretch to sit over
    run_end: dict[str, float] = {}
    for i, bt in enumerate(beats):
        sp = spans.get(bt["id"])
        if not sp:
            continue
        j = i
        while j + 1 < len(beats) and (beats[j + 1].get("title") or "") == (bt.get("title") or "") and spans.get(beats[j + 1]["id"]):
            j += 1
        run_end[bt["id"]] = spans[beats[j]["id"]][1]
    prev_w, prev_title = None, None
    changes = []
    for i, bt in enumerate(beats):
        sp = spans.get(bt["id"])
        if not sp:
            continue
        first = next((e for e in bt["shots"] if not e.get("gap")), None)
        w = graphics._when(cat, first) if first else None
        title = bt.get("title") or ""
        new_name = bool(title) and title not in OPENERS and title != prev_title
        prev_title = title
        long_enough = run_end.get(bt["id"], sp[1]) - sp[0] >= DESIGNS["chapter"]["dur"] + CHAPTER_ROOM_S
        if i > 0 and new_name and long_enough and w and prev_w:
            gap_h = (w - prev_w).total_seconds() / 3600.0
            if gap_h >= CHAPTER_GAP_H or w.date() != prev_w.date():
                changes.append((gap_h, sp[0], bt))
        if w:
            prev_w = w
    changes.sort(key=lambda x: -x[0])
    j = 0   # (the biggest change that has room ranks first, and at most two)
    for gap_h, a, bt in changes:
        if j == 2:
            break
        d = DESIGNS["chapter"]["dur"]
        t = _first_free(a + 0.3, a + 2.0 + d, d, busy)
        when = "another day" if gap_h >= 24 or gap_h < 0 else f"{gap_h:.0f} hour{'s' if round(gap_h) != 1 else ''} later"
        j += add("chapter", t, d, f"A new chapter: “{bt['title']}” starts {when}", 8 - j * 3)
    # a stop with more to show than the cut kept: a scrapbook page over its stillest held shot
    # (on a quick cut no shot is as long as the page: it starts in the held
    # shot and runs on a little; the stillest held shot that has room wins)
    held = []
    for bt in beats:
        clips_in = {(e.get("id") or "").split("~")[0] for e in bt["shots"] if not e.get("gap")}
        n = len({cat.shots[s].clip_id for s in clips_in if s in cat.shots})
        if n < SCRAP_CLIPS:
            continue
        for b2, e, a, z in es:
            if b2 is not bt or z - a < HELD_S:
                continue
            _, s = _clip_of(cat, e)
            act = float(getattr(s, "activity", 50.0) or 50.0)
            held.append(((n, -act), a, z, bt))
    held.sort(key=lambda x: x[0], reverse=True)
    d = DESIGNS["scrapbook"]["dur"]
    for _, a, z, bt in held:
        t = _first_free(a + 0.2, max(z + 1.5, a + 0.2 + d + SCRAP_PAST_S), d, busy)
        if t is not None and t < z:
            spot, covers = spot_for("scrapbook", board, cat, clips, t, d)
            if covers > FACE_OK:   # faces wherever it goes: another held shot, or none
                continue
            add("scrapbook", t, d, f"“{bt['title']}” has more than the cut kept: a page of it"
                + (", kept off the faces" if spot else ""), 7, place=spot)
            break
    # arriving somewhere with a name
    # (never a name a caption already says: Make puts the place above a
    # stop's line, and the same name twice reads as a mistake)
    from . import overlays as ov
    said = " ".join(f"{o.get('text') or ''} {o.get('sub') or ''}" for o in ov.resolve(board)).lower()
    seen_parts = set()
    for s in graphics.stops(board, cat, found)[1:] if found else []:
        if not s.get("name") or s["name"].lower() in said:
            continue
        h = graphics._at(board, s["start"])
        if not h or h[0]["id"] in seen_parts:
            continue
        seen_parts.add(h[0]["id"])
        d = DESIGNS["place"]["dur"]
        t = _first_free(s["start"] + 0.4, s["start"] + 3.0 + d, d, busy)   # begins within 3 s of arriving
        add("place", t, d, f"Arriving at {s['name']}", 6)
        break
    # one person in a held shot: a pencil arrow at them, words left to her
    for bt, e, a, z in es:
        if z - a < HELD_S or a < FIRST_S:
            continue
        cid, _ = _clip_of(cat, e)
        if not cid:
            continue
        mid_src = e["start"] + (e["end"] - e["start"]) / 2
        pt = _person_at(clips, cid, mid_src)
        if pt is None or e.get("mirror") or e.get("rotate"):
            continue
        d = min(DESIGNS["arrow"]["dur"], z - a - 0.3)
        t = _first_free(a + 0.3, z, d, busy)
        add("arrow", t, d, "One person in a held shot: an arrow at them, your words beside it", 5, extra={"point": pt})
        break
    out.sort(key=lambda c: -c["rank"])
    return out


def suggest(board: dict, cat, name: str = "", found: dict | None = None, clips: dict | None = None,
            mine: dict | None = None, quiet_end: bool = False) -> dict:
    """The few moments that get a design: {picks, held, why}. `held` are the
    moments that also fit but were left for the budget, said so."""
    from . import graphics
    es = graphics._entries(board or {})
    total = es[-1][3] if es else 0.0
    if total < MIN_LEN_S:
        return {"picks": [], "held": [], "why": f"At {total:.0f} s the video is too short for graphics to help."}
    budget = min(MAX_PICKS, max(1, round(total / PER_S)))
    picks, held = [], []
    for c in candidates(board, cat, name, found, clips, mine, quiet_end):
        a, z = c["start"], c["start"] + c["dur"]
        if len(picks) < budget and all(z + GAP_S <= p["start"] or a >= p["start"] + p["dur"] + GAP_S for p in picks):
            picks.append(c)
        else:
            held.append(c)
    picks.sort(key=lambda c: c["start"])
    why = (f"{len(picks)} design{'s' if len(picks) != 1 else ''} for {total:.0f} s: only where one fits, the rest left as filmed."
           if picks else "Nothing here asks for a graphic; the video is left as it is.")
    return {"picks": picks, "held": held, "why": why, "budget": budget}


def ops_for(picks: list[dict]) -> list[dict]:
    """The add_graphic ops for the director's picks (one undoable turn)."""
    ops = []
    for c in picks:
        op = {"op": "add_graphic", "piece": "motion", "design": c["design"], "params": c["params"], "dur": c["dur"],
              **({"place": c["place"]} if c.get("place") else {})}
        if c.get("anchor", {}).get("to") == "end":
            op.update(anchor={"to": "end"}, at=c["dur"])
        else:
            op["start"] = c["start"]
        ops.append(op)
    return ops


# --------------------------------------------------------------------------
# with AI agreed: the model chooses among the director's moments and may
# only use words it was given. One call, priced first.
# --------------------------------------------------------------------------

AI_IN, AI_OUT = 1400, 700   # tokens [prior; the real cost is read from the reply]

PICK_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["keep", "words"],
    "properties": {
        "keep": {"type": "array", "items": {"type": "integer"}},
        "words": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                             "required": ["moment", "param", "text"],
                                             "properties": {"moment": {"type": "integer"}, "param": {"type": "string"},
                                                            "text": {"type": "string"}}}},
    },
}
PICK_SYSTEM = (
    "You are the creative director of a creator's vlog. Graphics are drawn over her own footage, sparingly, in an editorial "
    "style (indie magazine, visual diary, fashion film). You are given moments where a graphic could fit, each with why. "
    "Keep only the few that make the video better; leaving the video alone is often right. Never more than the budget. "
    "You may change a design's words only to one of the phrases you are given (her own words, place names, part names); "
    "never write new words. Answer with the indexes to keep and any word changes.")


def price() -> dict:
    from . import oai
    p_in, _, p_out = oai.PRICES.get(oai.model(), oai.DEAREST)
    per = (AI_IN * p_in + AI_OUT * p_out) / 1e6
    return {"most": round(per, 4), "model": oai.model()}


def ai_pick(cands: list[dict], budget: int, phrases: list[str], ask=None) -> tuple[list[dict], dict]:
    """The model's choice among `cands`, checked: indexes it was given, no
    more than `budget`, words only from `phrases`. -> (picks, usage)."""
    from . import oai
    lines = [f"{i}: {c['design']} at {c['start']:.1f}s for {c['dur']:.1f}s -- {c['why']}; words now: "
             + json.dumps({k: v for k, v in c["params"].items() if isinstance(v, str) and v})
             for i, c in enumerate(cands)]
    content = [{"type": "text", "text": f"Budget: {budget}.\nMoments:\n" + "\n".join(lines)
                + "\nPhrases you may use:\n" + "\n".join(f"- {p}" for p in phrases[:40])}]
    ans, usage = (ask or oai.ask_json)(PICK_SYSTEM, content, PICK_SCHEMA, "motion_pick", 2000)
    allowed = {p.strip().lower(): p.strip() for p in phrases if p and p.strip()}
    keep = []
    for i in ans.get("keep") or []:
        if isinstance(i, int) and 0 <= i < len(cands) and i not in keep:
            keep.append(i)
    keep = keep[:budget]
    out = [json.loads(json.dumps(cands[i])) for i in keep]
    for w in ans.get("words") or []:
        i = w.get("moment")
        if i not in keep:
            continue
        c = out[keep.index(i)]
        txt = (w.get("text") or "").strip()
        sc = schema(c["design"]).get(w.get("param") or "")
        if not sc or sc["kind"] != "text" or txt.lower() not in allowed:
            continue    # a word it was not given is dropped, never used
        c["params"][w["param"]] = clean_param(c["design"], w["param"], allowed[txt.lower()])
    # the picks must still sit apart, as the rules' do
    out.sort(key=lambda c: c["start"])
    spaced = []
    for c in out:
        if all(c["start"] >= p["start"] + p["dur"] + GAP_S or c["start"] + c["dur"] + GAP_S <= p["start"] for p in spaced):
            spaced.append(c)
    return spaced, usage


# --------------------------------------------------------------------------
# changes in plain words: rules first, the same ops as a click
# --------------------------------------------------------------------------

COLOUR_WORDS = {**{k: v for k, v in INKS.items()}, "black": INKS["ink"], "dark": INKS["ink"], "red": INKS["rust"],
                "pink": INKS["blush"], "green": INKS["sage"], "blue": INKS["sky"], "yellow": INKS["butter"],
                "warm": INKS["cream"], "terracotta": INKS["rust"], "grey": INKS["pencil"], "gray": INKS["pencil"]}
FACE_WORDS = {"handwritten": "hand", "hand": "hand", "pencil": "hand", "marker": "marker", "serif": "serif-italic",
              "italic": "serif-italic", "magazine": "serif-italic", "sans": "sans-light", "thin": "sans-light",
              "typewriter": "mono", "mono": "mono"}
PLACE_WORDS = {"top": (None, 0.22), "bottom": (None, 0.78), "left": (0.25, None), "right": (0.75, None),
               "middle": (0.5, 0.5), "centre": (0.5, 0.5), "center": (0.5, 0.5)}


def say(g: dict, text: str) -> tuple[list[dict], str] | None:
    """One sentence about one motion design -> (ops, what it does), or None
    when the rules can't read it. Never more than this graphic."""
    s = (text or "").strip()
    low = s.lower()
    gid, design = g["id"], g.get("design")
    if not s:
        return None
    if re.search(r"\b(remove|delete|get rid of|take (it|this) (off|out))\b", low):
        return [{"op": "drop_graphic", "graphic": gid}], "removed"
    if re.search(r"\b(turn (it |this )?off|hide|disable|switch (it )?off)\b", low):
        return [{"op": "edit_graphic", "graphic": gid, "off": True}], "switched off"
    if re.search(r"\b(turn (it |this )?(back )?on|show it|enable|switch (it )?on)\b", low):
        return [{"op": "edit_graphic", "graphic": gid, "off": False}], "switched on"
    if design not in DESIGNS:
        return None
    sc = schema(design)
    patch: dict = {}
    op: dict = {"op": "edit_graphic", "graphic": gid}
    m = re.search(r"[\"“'‘](.+?)[\"”'’]\s*$", s) or re.search(r"[\"“‘](.+?)[\"”’]", s)
    m2 = re.search(r"\b(?:say|says|saying|read|reads|call it|change (?:the )?(?:words|text|it) to|write)\s+(.+)$", s, re.I)
    words = (m.group(1) if m else (m2.group(1) if m2 else None))
    if words is not None:
        key = next((k for k in ("title", "name", "line1", "words", "line", "label", "place") if k in sc), None)
        if key is None:
            return None
        patch[key] = words.strip().strip("\"“”'‘’").strip()
    for w, f in FACE_WORDS.items():
        if re.search(rf"\b{w}\b", low) and "face" in sc and f in sc["face"]["options"]:
            patch["face"] = f
            break
    if words is None:
        for w, hexv in COLOUR_WORDS.items():
            if re.search(rf"\b{w}\b", low) and "ink" in sc:
                patch["ink"] = hexv
                break
    if re.search(r"\b(slower|calmer|gentler)\b", low):
        patch["pace"] = "slow"
    elif re.search(r"\b(faster|quicker|snappier)\b", low):
        patch["pace"] = "quick"
    for w in ("underline", "circle", "stars", "heart", "shine", "squiggle"):
        if design == "doodle" and re.search(rf"\b{w}\b", low):
            patch["kind"] = w
    if re.search(r"\b(bigger|larger|more visible)\b", low):
        op["size"] = round(min(3.0, (g.get("size") or 1.0) * 1.25), 3)
    elif re.search(r"\b(smaller|subtler|quieter|less)\b", low):
        op["size"] = round(max(0.4, (g.get("size") or 1.0) / 1.25), 3)
    if re.search(r"\b(longer|stay longer|hold longer)\b", low):
        op["dur"] = round(min(30.0, float(g.get("dur") or (g["shown_end"] - g["start"])) + 1.0), 2)
    elif re.search(r"\b(shorter|less time)\b", low):
        op["dur"] = round(max(1.0, float(g.get("dur") or (g["shown_end"] - g["start"])) - 1.0), 2)
    where = [PLACE_WORDS[w] for w in PLACE_WORDS if re.search(rf"\b(to|at|on|in) the {w}\b|\b{w}\b(?= (of|corner))", low)
             or re.search(rf"\bmove (it )?(to the )?{w}\b", low)]
    if where:
        x, y = 0.5, 0.5
        for wx, wy in where:
            x = wx if wx is not None else x
            y = wy if wy is not None else y
        op["place"] = {"x": x, "y": y, "scale": g.get("size") or 1.0}
    for d, meta in DESIGNS.items():
        if d != design and re.search(rf"\b(use|make it|as) (an? |the )?{re.escape(meta['label'].lower())}\b", low):
            op["design"] = d
            break
    if patch:
        op["params"] = patch
    if len(op) == 2:
        return None
    try:   # checked here so a sentence that reads but can't land says so
        for k, v in (op.get("params") or {}).items():
            clean_param(op.get("design") or design, k, v)
    except MotionError:
        return None
    return [op], "changed"


SAY_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["understood", "params", "size", "dur"],
    "properties": {
        "understood": {"type": "boolean"},
        "params": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["key", "value"],
                                              "properties": {"key": {"type": "string"}, "value": {"type": "string"}}}},
        "size": {"type": "number", "description": "-1 = leave it"},
        "dur": {"type": "number", "description": "-1 = leave it"},
    },
}


def ai_say(g: dict, text: str, ask=None) -> tuple[list[dict], dict]:
    """A sentence the rules couldn't read, answered as a patch to this one
    graphic's parameters; every value checked by `clean_param`."""
    from . import oai
    design = g["design"]
    sc = schema(design)
    desc = [f"- {p['key']} ({p['kind']}{': ' + ', '.join(p['options']) if p.get('options') else ''}): "
            f"{json.dumps(g['params'].get(p['key']))}" for p in sc.values() if p["kind"] in ("text", "choice", "colour")]
    system = ("You change one motion graphic over a creator's own footage. Answer only with values for the parameters "
              "listed; a colour is #rrggbb; a choice is one of its options; words only as the creator said them. "
              "understood=false if the sentence asks for something these parameters can't do.")
    content = [{"type": "text", "text": f"Graphic: {label(design)}. Size {g.get('size') or 1}. Parameters:\n"
                + "\n".join(desc) + f"\nThe creator says: {text}"}]
    ans, usage = (ask or oai.ask_json)(system, content, SAY_SCHEMA, "motion_say", 800)
    if not ans.get("understood"):
        return [], usage
    op: dict = {"op": "edit_graphic", "graphic": g["id"]}
    patch = {}
    for kv in ans.get("params") or []:
        k = kv.get("key")
        if k not in sc or sc[k]["kind"] not in ("text", "choice", "colour"):
            continue
        try:
            patch[k] = clean_param(design, k, kv.get("value"))
        except MotionError:
            continue
    if patch:
        op["params"] = patch
    if isinstance(ans.get("size"), (int, float)) and ans["size"] > 0:
        op["size"] = round(min(3.0, max(0.4, float(ans["size"]))), 3)
    if isinstance(ans.get("dur"), (int, float)) and ans["dur"] > 0:
        op["dur"] = round(min(30.0, max(1.0, float(ans["dur"]))), 2)
    return ([op] if len(op) > 2 else []), usage


# --------------------------------------------------------------------------
# for the browser: the gallery's samples, and a design's stills as URLs
# --------------------------------------------------------------------------

SAMPLE = {
    "issue": {"title": "sunday in soho", "kicker": "Sunday · October 19"},
    "credits": {"line1": "Morning light", "line2": "the long way round"},
    "chapter": {"number": "02", "name": "Coffee"},
    "arrow": {"words": "best seat"},
    "doodle": {"kind": "circle"},
    "place": {"place": "Soho", "when": "9:41 am"},
    "margin": {"label": "fig. 03", "words": "the bakery on the corner"},
    "intro": {"name": "a slow week", "entry": "OCT 19", "place": "Lisbon"},
    "outro": {"line": "see you soon", "small": "fin.", "date": "Oct 19 2026"},
    "scrapbook": {"stills": [{"clip": "sample01", "t": 0, "a": 0.75}, {"clip": "sample02", "t": 0, "a": 1.33},
                             {"clip": "sample03", "t": 0, "a": 0.75}], "label": "the market"},
    "contact": {"stills": [{"clip": f"sample0{i}", "t": 0, "a": 0.75} for i in range(1, 5)], "label": "fig. 2 — the market"},
}


def catalogue() -> list[dict]:
    """Every design, what it is, its parameters' schema and a sample
    composition (a scrapbook's prints are grey where her frames will be)."""
    out = []
    for d in ORDER:
        meta = DESIGNS[d]
        # a scrapbook's tile shows the prints' places in grey, where her frames will be
        sample = build(d, clean_params(d, SAMPLE.get(d, {})), "sample")
        out.append({"id": d, "label": meta["label"], "line": meta["line"], "cap": meta["cap"],
                    "cap_label": CAPABILITIES[meta["cap"]], "dur": meta["dur"], "hang": meta["hang"],
                    "params": [{k: v for k, v in p.items()} for p in meta["params"]], "sample": sample})
    return out


def still_url(clip: str, t: float) -> str:
    return f"/api/motion/still/{clip}/{int(round(t * 1000))}.jpg"


def with_sources(comp: dict, url) -> dict:
    """The composition as the browser needs it: every photo layer given the
    URL of her frame (`url(clip, t)`)."""
    if not any(l.get("t") == "photo" for l in comp.get("layers", [])):
        return comp
    c = json.loads(json.dumps(comp))
    for l in c["layers"]:
        if l.get("t") == "photo":
            l["src"] = url(l["still"]["clip"], l["still"]["t"])
    return c


def can(board: dict | None, cat, t: float) -> dict[str, str | None]:
    """Per design at the playhead: None = ready, else why not."""
    if not board or not board.get("beats"):
        return {d: "Make your video first" for d in DESIGNS}
    out = {d: None for d in DESIGNS}
    n = len(stills_for(board, cat, t))
    if n < 2:
        out["scrapbook"] = "Needs two other clips in this part of the video"
    if n < 3:
        out["contact"] = "Needs three other clips in this part of the video"
    return out


def time_of(w: datetime | None, offset: float = 0.0) -> str:
    return _clock(w + timedelta(seconds=offset)) if w else ""
