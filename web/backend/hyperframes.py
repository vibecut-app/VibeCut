"""HyperFrames: an optional engine for the final render of a motion design.

HyperFrames (HeyGen, Apache 2.0, github.com/heygen-com/hyperframes) turns an
HTML composition into video by playing it in headless Chrome frame by frame
and encoding with FFmpeg; it can write a PNG sequence with alpha, so a
design comes out as a transparent overlay. It needs Node 22.19+, FFmpeg and
a Chrome it downloads itself, none of which VibeCut installs: this module
finds a `hyperframes` binary the creator installed (VIBECUT_HYPERFRAMES, or
on PATH, or web/frontend/node_modules/.bin), and never runs `npx`, which
would fetch it from the network.

Nothing here is code a model wrote. `compile` turns motion.py's layer list
(data) into HTML with our own fixed templates: CSS keyframes only (no
GSAP, no script), the bundled OFL / Apache fonts copied beside it, her
frames as local JPEG files, and a Content-Security-Policy that lets the page
load nothing but those files -- no network, no other file. The browser's
own interpreter (motionDraw.ts) draws the same layers for the live preview
and the export; a HyperFrames render, where it exists, is an alternative
final picture of the same composition, cached by the composition's hash.

Tried with HyperFrames 0.10.44 on the dev Mac (2026-12-14): a 4.2 s design
at 1080 x 1920 came out as 126 RGBA PNGs in about 16 s (Chrome's GPU, 4
workers). `tests/test_motion.py` drives the plumbing with a stand-in binary;
`VIBECUT_HYPERFRAMES_LIVE=1` also renders one design through the real one.
"""

from __future__ import annotations

import html
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import motion
from .indexer import CACHE

ROOT = CACHE / "motion" / "hyperframes"
FONTS = Path(__file__).resolve().parents[1] / "frontend" / "public" / "fonts"
TIMEOUT_S = 600
# The page has no script of its own (compile_html writes none, and every word
# in it is escaped; tests/test_motion.py checks both). HyperFrames adds its
# player to the page as an inline script, which seeks the CSS animations frame
# by frame, so inline scripts must be allowed or nothing renders ("__hf not
# ready", the first real render). Everything a script could reach out with
# stays shut: no network, no other origin, no file beyond the folder.
# HyperFrames also hands the page's own fonts and stills back as data: URLs,
# so 'self' alone drew every word in a system font (a render with the policy
# against one without it); data: is the folder's own bytes, nothing fetched.
CSP = ("default-src 'none'; img-src 'self' data:; font-src 'self' data:; style-src 'unsafe-inline'; "
       "script-src 'unsafe-inline'; connect-src 'none'; media-src 'none'; frame-src 'none'; "
       "object-src 'none'; base-uri 'none'; form-action 'none'")
PAGE = 3      # what compile_html writes; a change makes every cached folder new
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1"}


def binary() -> str | None:
    """The creator's own HyperFrames CLI, or None. Never npx."""
    env = os.environ.get("VIBECUT_HYPERFRAMES")
    if env:
        return env if os.access(env, os.X_OK) else None
    local = Path(__file__).resolve().parents[1] / "frontend" / "node_modules" / ".bin" / "hyperframes"
    if local.exists():
        return str(local)
    return shutil.which("hyperframes")


def status() -> dict:
    b = binary()
    return {"ready": bool(b), "why": None if b else
            "HyperFrames isn't installed on this computer, which changes nothing here."}


# --------------------------------------------------------------------------
# composition -> HTML (our templates; the layer list is data)
# --------------------------------------------------------------------------

def _css_num(x: float) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".") or "0"


# Fontsource's latin / latin-ext ranges, for the faces graphicDraw.ts adds
# itself (fonts.css doesn't list them); the same strings as its LATIN / LATIN_EXT.
LATIN = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,"
         "U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD")
LATIN_EXT = ("U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,"
             "U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF")


def _range_of(name: str, ranges: dict[str, str]) -> str | None:
    if name in ranges:
        return ranges[name]
    return LATIN_EXT if "-latin-ext-" in name else LATIN if "-latin-" in name else None


def _ranges() -> dict[str, str]:
    """Each bundled font file's unicode-range, as the app's fonts.css gives it.
    A face split into latin and latin-ext files needs them: without a range
    the later file wins for every letter and, having no basic latin, hands
    the words to a system font (the first real render showed it)."""
    css = FONTS / "fonts.css"
    out: dict[str, str] = {}
    if not css.exists():
        return out
    for block in css.read_text().split("@font-face")[1:]:
        url = re.search(r"url\(([^)]+)\)", block)
        rng = re.search(r"unicode-range:\s*([^;]+);", block)
        if url and rng:
            out[Path(url.group(1).strip("'\"")).name] = rng.group(1).strip()
    return out


def _font_faces() -> str:
    out, ranges = [], _ranges()
    for f in motion.FACES.values():
        for file in f["files"]:
            name = Path(file).name
            r = _range_of(name, ranges)
            rng = f"unicode-range:{r};" if r else ""
            out.append(f"@font-face{{font-family:'{f['family']}';font-weight:{f['weight']};font-style:{f['style']};"
                       f"src:url('fonts/{name}') format('woff2');{rng}}}")
    return "\n".join(out)


def _anim(name: str, move: str, at: float, dur: float) -> tuple[str, str]:
    """(keyframes, the element's animation) for one entrance."""
    frames = {
        "fade": "from{opacity:0}to{opacity:1}",
        "rise": "from{opacity:0;transform:translateY(0.6em)}to{opacity:1;transform:none}",
        "drop": "from{opacity:0;transform:scale(1.08) rotate(var(--r0))}to{opacity:1;transform:scale(1) rotate(0deg)}",
        "stamp": "from{opacity:0;transform:scale(1.4)}to{opacity:1;transform:none}",
        "wipe": "from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}",
        "type": "from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}",
        "draw": "from{stroke-dashoffset:var(--len)}to{stroke-dashoffset:0}",
    }.get(move, "from{opacity:1}to{opacity:1}")
    ease = "steps(18,end)" if move == "type" else "cubic-bezier(0.22,1,0.36,1)"
    return (f"@keyframes {name}{{{frames}}}",
            f"animation:{name} {max(0.01, dur):.3f}s {ease} {at:.3f}s both;")


def compile_html(comp: dict, w: int, h: int, dur: float, fps: int = 30, photos: dict | None = None,
                 comp_id: str = "vibecut-motion") -> str:
    """One composition as a HyperFrames HTML page, transparent where nothing
    is drawn. `photos`: still key -> local file name beside the page."""
    u = min(w, h)
    ax, ay = comp["at"]["x"] * w, comp["at"]["y"] * h
    keys, els = [], []
    svg = []
    for i, l in enumerate(comp["layers"]):
        name = f"m{i}"
        a = l.get("in") or {"move": "none", "at": 0, "dur": 0}
        kf, an = _anim(name, a["move"], a["at"], a["dur"])
        keys.append(kf)
        t = l["t"]
        if t == "text":
            f = motion.FACES[l["face"]]
            size = l["size"] * u
            tx = {"left": "0", "center": "-50%", "right": "-100%"}[l.get("align", "left")]
            words = html.escape(l["text"].upper() if l.get("case") == "upper" else l["text"].lower() if l.get("case") == "lower" else l["text"])
            els.append(f"<div class='t' style=\"left:{_css_num(ax + l['x'] * u)}px;top:{_css_num(ay + l['y'] * u)}px;"
                       f"transform:translate({tx},-70%) rotate({l.get('rotate', 0)}deg);font-family:'{f['family']}';"
                       f"font-weight:{f['weight']};font-style:{f['style']};font-size:{_css_num(size)}px;"
                       f"letter-spacing:{_css_num(l.get('track', 0) * size)}px;color:{l['ink']};\">"
                       f"<span style=\"display:inline-block;{an}\">{words}</span></div>")
        elif t in ("line", "stroke"):
            pts = [[l["x1"], l["y1"]], [l["x2"], l["y2"]]] if t == "line" else l["pts"]
            xy = [(ax + x * u, ay + y * u) for x, y in pts]
            length = sum(math.dist(xy[j], xy[j + 1]) for j in range(len(xy) - 1)) or 1
            d = "M" + " L".join(f"{_css_num(x)} {_css_num(y)}" for x, y in xy)
            svg.append(f"<path d='{d}' fill='none' stroke='{l['ink']}' stroke-width='{_css_num(l['w'] * u)}' "
                       f"stroke-linecap='round' stroke-linejoin='round' stroke-dasharray='{length:.1f}' "
                       f"style='--len:{length:.1f};{an}'/>")
        elif t == "dot":
            svg.append(f"<circle cx='{_css_num(ax + l['x'] * u)}' cy='{_css_num(ay + l['y'] * u)}' r='{_css_num(l['r'] * u)}' "
                       f"fill='{l['ink']}' style='transform-box:fill-box;transform-origin:center;{an}'/>")
        elif t == "rect":
            els.append(f"<div style=\"position:absolute;left:{_css_num(ax + (l['x'] - l['w'] / 2) * u)}px;"
                       f"top:{_css_num(ay + (l['y'] - l['h'] / 2) * u)}px;width:{_css_num(l['w'] * u)}px;"
                       f"height:{_css_num(l['h'] * u)}px;background:{l['fill']};opacity:{l.get('op', 1)};"
                       f"transform:rotate({l.get('rotate', 0)}deg);\"><div style=\"width:100%;height:100%;{an}\"></div></div>")
        elif t == "photo":
            src = (photos or {}).get(f"{l['still']['clip']}@{l['still']['t']}")
            b, foot = l.get("border", 0) * u, l.get("foot", 0) * u
            wpx, hpx = l["w"] * u, l["h"] * u
            img = f"<img src='{html.escape(src)}' style='width:{_css_num(wpx)}px;height:{_css_num(hpx)}px;object-fit:cover;display:block'>" if src else ""
            els.append(f"<div style=\"position:absolute;left:{_css_num(ax + l['x'] * u - wpx / 2 - b)}px;"
                       f"top:{_css_num(ay + l['y'] * u - hpx / 2 - b)}px;padding:{_css_num(b)}px {_css_num(b)}px "
                       f"{_css_num(b + foot)}px;background:{l.get('paper') or 'transparent'};"
                       f"transform:rotate({l.get('rotate', 0)}deg);--r0:{l.get('rotate', 0) * 0.5:.1f}deg;"
                       f"box-shadow:0 {_css_num(0.006 * u)}px {_css_num(0.02 * u)}px rgba(0,0,0,0.35);{an}\">{img}</div>")
    out = comp.get("out") or 0.5
    body = "\n".join(els)
    return f"""<!doctype html>
<html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<style>
{_font_faces()}
html,body{{margin:0;padding:0;background:transparent;overflow:hidden}}
#root{{position:relative;width:{w}px;height:{h}px;animation:vcout {out:.3f}s ease-in {max(0.0, dur - out):.3f}s both}}
@keyframes vcout{{from{{opacity:1}}to{{opacity:0}}}}
.t{{position:absolute;white-space:nowrap;text-shadow:0 {_css_num(0.003 * u)}px {_css_num(0.02 * u)}px rgba(0,0,0,0.5)}}
svg{{position:absolute;left:0;top:0}}
{chr(10).join(keys)}
</style></head>
<body>
<div id="root" data-composition-id="{html.escape(comp_id)}" data-start="0" data-duration="{dur:.3f}" data-width="{w}" data-height="{h}" data-fps="{fps}">
{body}
<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{''.join(svg)}</svg>
</div>
</body></html>
"""


def prepare(comp: dict, w: int, h: int, dur: float, fps: int, still_file) -> Path:
    """A render folder: the page, its fonts, her frames. `still_file(clip, t)`
    -> a local JPEG path. Cached by what it will draw."""
    key = motion.comp_hash({"c": comp, "w": w, "h": h, "d": round(dur, 3), "f": fps, "page": PAGE})
    d = ROOT / key
    page = d / "index.html"
    if page.exists():
        return d
    (d / "fonts").mkdir(parents=True, exist_ok=True)
    for f in motion.FACES.values():
        for file in f["files"]:
            src = FONTS / file
            if src.exists():
                shutil.copyfile(src, d / "fonts" / src.name)
    photos = {}
    for i, l in enumerate(x for x in comp["layers"] if x.get("t") == "photo"):
        p = still_file(l["still"]["clip"], l["still"]["t"])
        name = f"still{i}.jpg"
        shutil.copyfile(p, d / name)
        photos[f"{l['still']['clip']}@{l['still']['t']}"] = name
    page.write_text(compile_html(comp, w, h, dur, fps, photos))
    return d


def render(folder: Path, fps: int = 30, run=subprocess.run) -> list[Path]:
    """The composition as transparent PNG frames, through the creator's
    HyperFrames. Raises when it isn't installed or the render fails."""
    out = folder / "frames"
    done = folder / "frames.json"
    if done.exists():   # rendered before: the same composition is the same frames
        return [folder / "frames" / n for n in json.loads(done.read_text())]
    b = binary()
    if not b:
        raise RuntimeError(status()["why"])
    # no keys in its environment, no usage reports, no update check
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")} | QUIET
    p = run([b, "render", "--format", "png-sequence", "--output", str(out), "--fps", str(fps),
             "--refuse-outside-files", "--quiet"],
            cwd=str(folder), env=env, capture_output=True, timeout=TIMEOUT_S)
    if p.returncode != 0:
        raise RuntimeError("HyperFrames couldn't render it: " + (p.stderr.decode(errors="ignore").strip()[-200:] or "unknown error"))
    frames = sorted(x.name for x in out.glob("*.png")) if out.exists() else []
    if not frames:
        raise RuntimeError("HyperFrames wrote no frames")
    done.write_text(json.dumps(frames))
    return [out / n for n in frames]
