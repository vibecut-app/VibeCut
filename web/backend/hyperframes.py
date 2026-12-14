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

Not tried: an actual HyperFrames render (it isn't installed on the dev
Mac). The CLI's flags are from its docs (render --format png-sequence
--output DIR --fps N); `tests/test_motion.py` drives the plumbing with a
stand-in binary.
"""

from __future__ import annotations

import html
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

from . import motion
from .indexer import CACHE

ROOT = CACHE / "motion" / "hyperframes"
FONTS = Path(__file__).resolve().parents[1] / "frontend" / "public" / "fonts"
TIMEOUT_S = 600
CSP = ("default-src 'none'; img-src 'self'; font-src 'self'; style-src 'unsafe-inline'; "
       "script-src 'none'; connect-src 'none'; media-src 'none'; frame-src 'none'")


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


def _font_faces() -> str:
    out = []
    for f in motion.FACES.values():
        for file in f["files"]:
            out.append(f"@font-face{{font-family:'{f['family']}';font-weight:{f['weight']};font-style:{f['style']};"
                       f"src:url('fonts/{Path(file).name}') format('woff2');}}")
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
    key = motion.comp_hash({"c": comp, "w": w, "h": h, "d": round(dur, 3), "f": fps})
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
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    p = run([b, "render", "--format", "png-sequence", "--output", str(out), "--fps", str(fps)],
            cwd=str(folder), env=env, capture_output=True, timeout=TIMEOUT_S)
    if p.returncode != 0:
        raise RuntimeError("HyperFrames couldn't render it: " + (p.stderr.decode(errors="ignore").strip()[-200:] or "unknown error"))
    frames = sorted(x.name for x in out.glob("*.png")) if out.exists() else []
    if not frames:
        raise RuntimeError("HyperFrames wrote no frames")
    done.write_text(json.dumps(frames))
    return [out / n for n in frames]
