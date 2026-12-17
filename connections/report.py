"""The connections side by side, as one page a person can judge by eye.

Numbers decide what is proposed; whether a proposed match *looks* like one
is for a person to say. So the page shows, for each of the strongest
connections, the last frame of the outgoing shot and the first frame of the
incoming one at their exact seconds, the two laid on each other the way the
connection says they land, what was measured (marked on the frames), and
everything else the connection claims. Then the sequences planned from them.

The page holds frames of the creator's footage, so it is written outside the
repository's tracked files (`out/`, which git ignores) and is never
committed.
"""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path

import numpy as np

from . import frames
from .graph import Graph
from .plan import Plan
from .propose import NAME, Connection
from .render import CAN, CANNOT
from .shot import Rep

SUN = (243, 218, 116)
RED = (229, 56, 43)


def _frame(r: Rep, t: float, long: int) -> np.ndarray:
    img = frames.still(r.rec, t, long) if r.rec else None
    if img is None and r.reel is not None and len(r.reel.rgb):
        small = r.reel.rgb[r.reel.frame_at(t)]
        h, w = small.shape[:2]
        k = max(1, long // max(h, w))
        img = np.kron(small, np.ones((k, k, 1), np.uint8))
    if img is None:
        return np.zeros((long, long * 9 // 16, 3), np.uint8)
    return frames.view(img, r.aspect).copy()


def _line(img: np.ndarray, x0: float, y0: float, x1: float, y1: float, colour=SUN, width: int = 2) -> None:
    h, w = img.shape[:2]
    n = int(max(abs(x1 - x0) * w, abs(y1 - y0) * h)) + 1
    xs = np.clip((np.linspace(x0, x1, n) * w).astype(int), 0, w - 1)
    ys = np.clip((np.linspace(y0, y1, n) * h).astype(int), 0, h - 1)
    for d in range(-(width // 2), width // 2 + 1):
        img[np.clip(ys + d, 0, h - 1), xs] = colour
        img[ys, np.clip(xs + d, 0, w - 1)] = colour


def mark(img: np.ndarray, m: dict) -> np.ndarray:
    """Draw what was measured on a frame: a box, the point lines run to, the way the picture travels, the way lines run."""
    if not m:
        return img
    if m.get("box"):
        x0, y0, x1, y1 = [float(np.clip(v, 0, 1)) for v in m["box"]]
        for a, b, c, d in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
            _line(img, a, b, c, d)
    if m.get("point"):
        x, y = m["point"]
        if 0 <= x <= 1 and 0 <= y <= 1:
            _line(img, x - 0.05, y, x + 0.05, y, RED, 3)
            _line(img, x, y - 0.03, x, y + 0.03, RED, 3)
        for cx, cy in ((0.02, 0.98), (0.98, 0.98)):
            _line(img, cx, cy, float(np.clip(x, 0, 1)), float(np.clip(y, 0, 1)), SUN, 1)
    if m.get("arrow"):
        vx, vy = m["arrow"]
        n = max(1e-6, float(np.hypot(vx, vy)))
        dx, dy = 0.3 * vx / n, 0.3 * vy / n * img.shape[1] / img.shape[0]
        _line(img, 0.5 - dx / 2, 0.5 - dy / 2, 0.5 + dx / 2, 0.5 + dy / 2, SUN, 3)
        _line(img, 0.5 + dx / 2, 0.5 + dy / 2, 0.5 + dx / 2 - 0.06 * (vx / n) + 0.04 * (vy / n), 0.5 + dy / 2 - 0.06 * (vy / n) - 0.04 * (vx / n), SUN, 3)
    if m.get("lines") is not None:
        a = np.radians(float(m["lines"]))
        dx, dy = 0.18 * np.cos(a), 0.18 * np.sin(a) * img.shape[1] / img.shape[0]
        for k in (-1, 0, 1):
            ox, oy = -k * 0.05 * np.sin(a), k * 0.05 * np.cos(a) * img.shape[1] / img.shape[0]
            _line(img, 0.5 + ox - dx, 0.12 + oy - dy, 0.5 + ox + dx, 0.12 + oy + dy, SUN, 2)
    return img


def laid(a: np.ndarray, b: np.ndarray, c: Connection) -> np.ndarray:
    """The outgoing frame laid half-through on the incoming one, moved the way the connection says it lands."""
    h, w = b.shape[:2]
    a = frames.resize(a, w, h).astype(np.float32)
    s = float((c.transform or {}).get("scale") or 1.0)
    dx, dy = ((c.transform or {}).get("slide") or [0.0, 0.0])[:2]
    if abs(s - 1) > 1e-3 or abs(dx) > 1e-3 or abs(dy) > 1e-3:
        ys = np.clip(np.round((np.arange(h) + 0.5 - h / 2 - dy * h) / s + h / 2 - 0.5).astype(int), 0, h - 1)
        xs = np.clip(np.round((np.arange(w) + 0.5 - w / 2 - dx * w) / s + w / 2 - 0.5).astype(int), 0, w - 1)
        a = a[ys][:, xs]
    return np.clip(0.5 * a + 0.5 * b.astype(np.float32), 0, 255).astype(np.uint8)


def _img(img: np.ndarray, alt: str) -> str:
    return f'<img alt="{html.escape(alt)}" src="data:image/jpeg;base64,{base64.b64encode(frames.jpeg(img)).decode()}">'


def _esc(x) -> str:
    return html.escape(str(x))


CSS = """
:root{color-scheme:dark}
body{margin:0;background:#1d1c1a;color:#f1ece2;font:15px/1.5 Inter,-apple-system,system-ui,sans-serif}
main{max-width:1180px;margin:0 auto;padding:32px 24px 80px}
h1{font:400 38px/1.1 'Instrument Serif',Georgia,serif;margin:0 0 6px}
h2{font:400 26px/1.2 'Instrument Serif',Georgia,serif;margin:44px 0 12px}
.label{font:12px 'Courier Prime',ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase;color:#e8843a}
.mono{font-family:'Courier Prime',ui-monospace,monospace}
p{margin:6px 0;max-width:78ch}
.card{background:#282623;border-radius:10px;padding:18px;margin:16px 0}
.row{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:12px 0}
.row figure{margin:0}
.row img{width:100%;border-radius:6px;display:block}
figcaption{font:12px 'Courier Prime',ui-monospace,monospace;color:#cfc8ba;margin-top:5px}
.head{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}
.head b{font:400 24px 'Instrument Serif',Georgia,serif}
.pill{font:12px 'Courier Prime',ui-monospace,monospace;padding:2px 8px;border-radius:99px;border:1px solid #6b665c}
.can{border-color:#f3da74;color:#f3da74}.near{border-color:#e8843a;color:#e8843a}.cannot{border-color:#e5382b;color:#e5382b}
table{border-collapse:collapse;width:100%;margin:8px 0}
td,th{text-align:left;vertical-align:top;padding:5px 10px 5px 0;border-top:1px solid #3a3733}
th{font:12px 'Courier Prime',ui-monospace,monospace;color:#cfc8ba;font-weight:400}
dl{display:grid;grid-template-columns:150px 1fr;gap:4px 14px;margin:10px 0}
dt{font:12px 'Courier Prime',ui-monospace,monospace;color:#e8843a;padding-top:3px}
dd{margin:0}
.strip{display:flex;gap:4px;overflow-x:auto;padding:6px 0;align-items:flex-start}
.strip figure{margin:0;flex:0 0 104px}
.strip img{width:104px;border-radius:4px;display:block}
.strip .join{flex:0 0 auto;align-self:center;font:11px 'Courier Prime',ui-monospace,monospace;color:#1d1c1a;background:#f3da74;border-radius:99px;padding:2px 7px}
.strip .join.cut{background:none;color:#8d877b;border:1px solid #4a463f}
details{margin:10px 0}summary{cursor:pointer}
"""


def _card(n: int, c: Connection, g: Graph, long: int) -> str:
    a, b = g.by_id[c.a], g.by_id[c.b]
    fa, fb = _frame(a, max(a.start, c.t_out - 1 / 30), long), _frame(b, c.t_in, long)
    both = laid(fa, fb, c)
    ma, mb = mark(fa.copy(), c.marks.get("a") or {}), mark(fb.copy(), c.marks.get("b") or {})
    ev = "".join(f"<tr><td>{_esc(e['what'])}</td><td class=mono>{_esc(e['value'])}</td><td>{_esc(e['against'])}"
                 f"{'' if e.get('place') is None else ' · above ' + format(e['place'] * 100, '.0f') + '% of them'}</td><td>{_esc(e['says'])}</td></tr>" for e in c.evidence)
    level = c.feasibility["level"]
    join = c.join.get("kind", "cut") + (f" {c.join['dur']:.1f} s" if c.join.get("dur") else "")
    return f"""
<section class=card>
  <div class=head><span class=label>{n:02d}</span><b>{_esc(NAME.get(c.kind, c.kind))}</b>
    <span class="pill {level}">{'the export can do this' if level == 'can' else 'close, not exact' if level == 'near' else 'cannot be drawn'}</span>
    <span class=pill>value {c.value:.2f}</span><span class=pill>confidence {c.confidence:.2f}</span><span class=pill>strength {c.strength:.2f}</span><span class=pill>{_esc(join)}</span></div>
  <div class=row>
    <figure>{_img(ma, 'before')}<figcaption>BEFORE · {_esc(a.name)} · last frame at {c.t_out:.2f} s</figcaption></figure>
    <figure>{_img(mb, 'after')}<figcaption>AFTER · {_esc(b.name)} · first frame at {c.t_in:.2f} s</figcaption></figure>
    <figure>{_img(both, 'laid on each other')}<figcaption>ONE LAID ON THE OTHER, as it would land</figcaption></figure>
  </div>
  <dl>
    <dt>Idea</dt><dd>{_esc(c.idea)}</dd>
    <dt>For the story</dt><dd>{_esc(c.why)}</dd>
    <dt>What has to be done</dt><dd>{_esc((c.transform or {}).get('says', 'nothing'))}</dd>
    <dt>Can it be drawn</dt><dd>{_esc(c.feasibility['says'])}</dd>
    <dt>The renderer needs</dt><dd>{_esc('; '.join(c.needs))}</dd>
    <dt>If it doesn't hold</dt><dd>{_esc(c.fallback)}</dd>
  </dl>
  <table><tr><th>Measured on these two frames</th><th>Value</th><th>Against</th><th>Which says</th></tr>{ev}</table>
</section>"""


def _strip(p: Plan, plain: Plan | None, thumb: int) -> str:
    cells = []
    for s in p.steps:
        img = _frame(s.rep, (s.t_in + s.t_out) / 2, thumb)
        cells.append(f"<figure>{_img(img, s.rep.name)}<figcaption>{_esc(s.rep.role)}<br>{s.t_in:.1f}–{s.t_out:.1f} s</figcaption></figure>")
        if s.join is not None:
            cut = s.join.kind == "cut"
            cells.append(f'<span class="join{" cut" if cut else ""}">{"cut" if cut else _esc(s.join.kind)}</span>')
    parts = " · ".join(f"{k} {v:+.2f}" for k, v in sorted(p.parts.items(), key=lambda kv: -abs(kv[1])))
    base = f" Without connections (plain cuts only) the same search scores {plain.score:.2f}." if plain is not None else ""
    return f"""
<section class=card>
  <div class=head><b>{_esc(p.mode)}</b><span class=pill>{len(p.steps)} shots · {p.seconds:.0f} s</span><span class=pill>score {p.score:.2f}</span></div>
  <div class=strip>{''.join(cells)}</div>
  <p>{_esc(' '.join(p.notes))}{_esc(base)}</p>
  <p class=mono style="color:#cfc8ba;font-size:12px">{_esc(parts)}</p>
</section>"""


def write(g: Graph, plans: dict[str, Plan], out: str | Path, title: str = "Connections", top: int = 30,
          plain: dict[str, Plan] | None = None, long: int = 360, thumb: int = 200, rendered: dict | None = None) -> Path:
    """The page (and the same facts as JSON beside it, without pictures)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    best = g.top(top)
    st = g.stats
    kinds = g.public()["kinds"]
    bars = "".join(f"<tr><td>{_esc(NAME.get(k, k))}</td><td class=mono>{v:.2f}</td></tr>" for k, v in (st.get("bars") or {}).items())
    secs = st.get("seconds") or {}
    shots = "".join(
        f"<tr><td class=mono>{_esc(r.name)}<br>{r.start:.1f}–{r.end:.1f} s</td><td>{_esc(r.role)}</td><td>{_esc(', '.join(r.objects[:5]))}</td>"
        f"<td>{_esc(r.poses.get('framing', ''))}</td><td>{_esc('; '.join(r.shapes) or '—')}</td>"
        f"<td>{_esc((r.camera or {}).get('moves', ''))}{' → closes ' + _esc(r.camera['closes']) if (r.camera or {}).get('closes') else ''}</td>"
        f"<td>{_esc(', '.join(r.emotion.get('leans', [])) or '—')} · energy {r.emotion.get('energy', 0):.2f}</td><td>{_esc(r.place or '')}</td></tr>"
        for r in g.reps)
    made = ""
    if rendered:
        made = "<h2>Rendered</h2>" + "".join(f"<p><span class=label>{_esc(k)}</span> {_esc(v)}</p>" for k, v in rendered.items())
    page = f"""<!doctype html><html lang=en><meta charset=utf-8><title>{_esc(title)}</title><style>{CSS}</style><main>
<span class=label>VibeCut · connection engine · debugging report</span>
<h1>{_esc(title)}</h1>
<p>{st.get('shots', len(g.reps))} shots. {st.get('pairs_scored', 0):,} ordered pairs scored from the index alone; {st.get('pairs_same_view', 0):,} more set aside as the same view twice.
{st.get('pairs_looked_at', 0)} pairs ({st.get('share_looked_at', 0) * 100:.1f}% of all) were looked at frame by frame, from {st.get('shots_read_at_film_rate', 0)} shots read at film rate
({st.get('frames_at_film_rate', 0):,} small frames). {st.get('connections', 0)} connections were proposed between {st.get('pairs_connected', 0)} pairs, and {st.get('callbacks', 0)} callbacks.
Time: shortlist {secs.get('shortlist', 0)} s, reading at film rate {secs.get('reels', 0)} s, random pairs {secs.get('null', 0)} s, ideas {secs.get('ideas', 0)} s.</p>
<p>By kind: {_esc(', '.join(f'{NAME.get(k, k)} {v}' for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])) or 'none')}.</p>
<details><summary>What a measurement has to beat on this shoot</summary>
<p>{st.get('random_pairs_measured', 0)} pairs picked at random were measured the same way. A connection is proposed only above the value 95% of them stay under (and never under a plain floor).</p>
<table><tr><th>Measurement</th><th>Bar</th></tr>{bars}</table></details>
<details><summary>What is not read, and what the export cannot draw</summary>
<p>Depth is not read (only whether lines run to a point). Limbs are not read (only face and body boxes, once a second). Feeling is not understood (only what the measurements lean towards). Movement is the whole picture's slide, push and turn on a 3 × 3 grid, not a per-pixel flow.</p>
<p>The export can draw: {_esc('; '.join(f'{k} ({v})' for k, v in CAN.items()))}.</p>
<p>It cannot: {_esc('; '.join(CANNOT))}. A connection that would need one of these says so and names what is done instead.</p></details>
<h2>The {len(best)} strongest connections</h2>
<p>The best idea of each two shots, no shot more than three times and no kind of idea more than a third of the list, so the page shows the range. Yellow marks are what was measured. Every connection found, in order, is in connections.json.</p>
{''.join(_card(i + 1, c, g, long) for i, c in enumerate(best))}
<h2>Sequences planned from them</h2>
{''.join(_strip(p, (plain or {}).get(m), thumb) for m, p in plans.items())}
{made}
<h2>Every shot as it was described</h2>
<details><summary>{len(g.reps)} shots</summary>
<table><tr><th>Shot</th><th>Job</th><th>Shows</th><th>People</th><th>Shapes</th><th>Camera</th><th>Leans</th><th>Place</th></tr>{shots}</table></details>
</main></html>"""
    f = out / "report.html"
    f.write_text(page)
    (out / "connections.json").write_text(json.dumps({
        "stats": st, "top": [c.public() for c in best], "plans": {m: p.public() for m, p in plans.items()},
        "plain": {m: p.public() for m, p in (plain or {}).items()}, "graph": g.public()}, indent=1, default=str))
    return f
