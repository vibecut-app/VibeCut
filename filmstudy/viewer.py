"""The study as something to scrub through, beside the film itself.

`write` puts two files next to the study: `viewer.html` and `study.js`
(the analysis as a script, so the page also opens straight from disk).
The page plays the film from the private folder, draws the shots, the
cuts, the camera's movement and the sound on one timeline, and for the
cut under the playhead shows what was measured and the reason given.

`serve` is a small local web server for it (127.0.0.1 only), with byte
ranges so the film can be scrubbed. Nothing is uploaded anywhere.
"""

from __future__ import annotations

import json
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Film study</title>
<style>
:root{--bg:#111820;--panel:#1b2530;--line:#2c3a49;--ink:#e3e9f0;--dim:#9fb0c2;--hot:#b8cde2;--warn:#f0b35a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,"Segoe UI",sans-serif}
header{padding:10px 16px;border-bottom:1px solid var(--line);display:flex;gap:16px;align-items:baseline;flex-wrap:wrap}
header h1{font-size:16px;margin:0;font-weight:600}header span{color:var(--dim)}
.warn{color:var(--warn)}
main{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(320px,1fr);gap:12px;padding:12px 16px}
video{width:100%;background:#000;border-radius:6px;display:block}
.bar{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:8px 0}
button,select{background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:5px;padding:5px 10px;font:inherit;cursor:pointer}
button:hover{border-color:var(--hot)}button.on{background:var(--hot);color:#111820}
.mono{font-family:ui-monospace,Menlo,monospace;font-size:13px}
canvas{width:100%;display:block;background:var(--panel);border-radius:6px;cursor:crosshair}
.card{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px;margin-bottom:10px}
.card h2{font-size:13px;margin:0 0 6px;color:var(--hot);font-weight:600;letter-spacing:.03em;text-transform:uppercase}
.tag{display:inline-block;border:1px solid var(--line);border-radius:10px;padding:1px 8px;margin:2px 4px 2px 0;font-size:12.5px;cursor:pointer}
.tag.high{border-color:#7fd1a1}.tag.medium{border-color:#b8cde2}.tag.low{border-color:#6b7a8a;color:var(--dim)}
table{border-collapse:collapse;width:100%;font-size:12.5px}td,th{padding:3px 6px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
tr.now{background:#28394c}tbody tr{cursor:pointer}
#list{max-height:340px;overflow:auto}#legend span{margin-right:12px;white-space:nowrap}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px}
dl{display:grid;grid-template-columns:auto 1fr;gap:2px 10px;margin:0}dt{color:var(--dim)}dd{margin:0}
a{color:var(--hot)}
@media(max-width:900px){main{grid-template-columns:1fr}}
</style></head><body>
<header><h1 id="title"></h1><span id="sub"></span><span id="missing" class="warn"></span></header>
<main>
<section>
  <video id="v" controls preload="auto"></video>
  <div class="bar">
    <button id="prevcut">&#9664; cut</button><button id="back">&minus;1 frame</button>
    <button id="fwd">+1 frame</button><button id="nextcut">cut &#9654;</button>
    <span>speed</span><button data-r="0.1">0.1&times;</button><button data-r="0.25">0.25&times;</button>
    <button data-r="0.5">0.5&times;</button><button data-r="1" class="on">1&times;</button>
    <button id="loop">loop this cut</button>
    <span class="mono" id="clock"></span>
  </div>
  <canvas id="tl" height="300"></canvas>
  <div class="bar">
    <span>show</span><select id="span"><option value="0">whole film</option><option value="20">20 s</option><option value="8" selected>8 s</option><option value="3">3 s</option></select>
    <span id="legend"></span>
  </div>
  <div class="card"><h2>Find a technique</h2><div id="filters"></div><div id="hits" class="mono"></div></div>
</section>
<section>
  <div class="card"><h2>Cut into this shot</h2><div id="cut"></div></div>
  <div class="card"><h2>This shot</h2><div id="shot"></div></div>
  <div class="card"><h2>Shots</h2><div id="list"><table><thead><tr><th>#</th><th>at</th><th>s</th><th>time</th><th>camera</th><th>cut in</th></tr></thead><tbody id="rows"></tbody></table></div></div>
</section>
</main>
<script src="study.js"></script>
<script>
const S = window.STUDY, C = S._curves, fps = S.film.fps, v = document.getElementById('v');
const KIND = {live:'#3f6f96', stepped:'#c98a3c', 'stop motion':'#c25d8a', still:'#7d8894', flash:'#e9e39a'};
const tax = S.taxonomy; let pick = null, loopCut = false;
v.src = S._video;
document.getElementById('title').textContent = (S.film.title||S.film.slug) + (S.film.maker ? ' — ' + S.film.maker : '');
const rd = S.film.read;
document.getElementById('sub').textContent = `${S.shots.length} shots · ${rd.to_s.toFixed(1)} s read · ${fps.toFixed(3)} fps`;
if (S.film.file_seconds && rd.to_s < S.film.file_seconds - 1 || S._whole && rd.to_s < S._whole - 1)
  document.getElementById('missing').textContent = `Only the first ${rd.to_s.toFixed(1)} s of ${(S._whole||S.film.file_seconds).toFixed(0)} s is on this machine.`;
const fmt = t => { const m = Math.floor(t/60), s = t - m*60; return m + ':' + s.toFixed(2).padStart(5,'0'); };
const shotAt = t => { let lo = 0, hi = S.shots.length - 1; while (lo < hi) { const m = (lo+hi+1)>>1; if (S.shots[m].t <= t + 1e-6) lo = m; else hi = m-1; } return lo; };
const frameOf = t => Math.round(t * fps);
const seek = t => { v.currentTime = Math.max(0, Math.min(t, rd.to_s - 0.001)); };
document.getElementById('back').onclick = () => { v.pause(); seek((frameOf(v.currentTime) - 1 + 0.3) / fps); };
document.getElementById('fwd').onclick = () => { v.pause(); seek((frameOf(v.currentTime) + 1 + 0.3) / fps); };
document.getElementById('prevcut').onclick = () => { const i = shotAt(v.currentTime - 0.05); seek(S.shots[Math.max(i - (v.currentTime - S.shots[i].t < 0.1 ? 1 : 0), 0)].t + 0.3/fps); };
document.getElementById('nextcut').onclick = () => { const i = shotAt(v.currentTime); if (i + 1 < S.shots.length) seek(S.shots[i+1].t + 0.3/fps); };
document.querySelectorAll('button[data-r]').forEach(b => b.onclick = () => { v.playbackRate = +b.dataset.r; document.querySelectorAll('button[data-r]').forEach(x => x.classList.toggle('on', x === b)); });
document.getElementById('loop').onclick = e => { loopCut = !loopCut; e.target.classList.toggle('on', loopCut); };
const tags = list => list.map(f => `<span class="tag ${f.confidence}" title="${(tax[f.id]||{}).what||''}" data-id="${f.id}">${(tax[f.id]||{name:f.id}).name} · ${f.confidence}</span>`).join('');
const cam = c => c.words.join(', ') + ` <span class="mono" style="color:var(--dim)">(pan ${c.pan}, zoom ${c.zoom}, trust ${c.conf})</span>`;
function renderList() {
  document.getElementById('rows').innerHTML = S.shots.map((s, i) => {
    const c = i ? S.cuts[i-1] : null;
    return `<tr data-i="${i}"><td>${i}</td><td class="mono">${fmt(s.t)}</td><td class="mono">${s.seconds.toFixed(2)}</td><td><span class="sw" style="background:${KIND[s.time.kind]}"></span>${s.time.kind}</td><td>${s.camera.words.join(', ')}</td><td>${c ? c.techniques.map(f => (tax[f.id]||{name:f.id}).name).join(', ') || 'plain' : ''}</td></tr>`; }).join('');
  document.querySelectorAll('#rows tr').forEach(r => r.onclick = () => seek(S.shots[+r.dataset.i].t + 0.3/fps));
}
function renderFilters() {
  const ids = Object.keys(S.counts).sort((a,b) => S.counts[b].n - S.counts[a].n);
  document.getElementById('filters').innerHTML = ids.map(id => `<span class="tag ${pick===id?'high':''}" data-id="${id}" title="${(tax[id]||{}).test||''}">${(tax[id]||{name:id}).name} · ${S.counts[id].n}</span>`).join('');
  document.querySelectorAll('#filters .tag').forEach(t => t.onclick = () => { pick = pick === t.dataset.id ? null : t.dataset.id; renderFilters(); draw(); });
  const where = pick ? instances(pick) : [];
  document.getElementById('hits').innerHTML = pick ? `<p>${tax[pick].what}<br><span style="color:var(--dim)">Why it works: ${tax[pick].why}<br>Named when: ${tax[pick].test}</span></p>` + where.map(w => `<a href="#" data-t="${w.t}">${fmt(w.t)}</a> <span style="color:var(--dim)">${w.confidence}</span>`).join(' &nbsp; ') : '';
  document.querySelectorAll('#hits a').forEach(a => a.onclick = e => { e.preventDefault(); seek(+a.dataset.t - 0.4); v.play(); });
}
const instances = id => S.cuts.flatMap(c => c.techniques.filter(f => f.id === id).map(f => ({t: c.t, confidence: f.confidence}))).concat(S.found.filter(f => f.id === id).map(f => ({t: f.t, confidence: f.confidence}))).sort((a,b) => a.t - b.t);
let lastShot = -1;
function renderNow() {
  const t = v.currentTime, i = shotAt(t), s = S.shots[i];
  document.getElementById('clock').textContent = `${fmt(t)} · frame ${frameOf(t)} · shot ${i}`;
  if (i === lastShot) return; lastShot = i;
  document.querySelectorAll('#rows tr').forEach(r => r.classList.toggle('now', +r.dataset.i === i));
  const row = document.querySelector(`#rows tr[data-i="${i}"]`); if (row) row.scrollIntoView({block:'nearest'});
  const vp = s.composition.vanishing, e = s.eye;
  document.getElementById('shot').innerHTML = `<dl>
    <dt>when</dt><dd class="mono">${fmt(s.t)} – ${fmt(s.end_t)} · ${s.seconds.toFixed(2)} s · ${s.frames} frames</dd>
    <dt>time</dt><dd>${s.time.kind} <span class="mono" style="color:var(--dim)">(frames repeated ${Math.round(s.time.held*100)}%, frame-to-frame likeness ${s.time.same})</span></dd>
    <dt>camera</dt><dd>${cam(s.camera)}</dd>
    <dt>pace</dt><dd>${s.pace.ratio}× the shots around it</dd>
    <dt>frame</dt><dd>symmetry ${s.composition.symmetry}; lines ${s.composition.lines.angle}° (${s.composition.lines.strength})${vp ? `; lines meet at ${vp.x}, ${vp.y} (${Math.round(vp.support*100)}% agree)` : ''}${e ? `; eye at ${e.x}, ${e.y}` : ''}</dd>
    ${s.heard && s.heard.length ? `<dt>heard</dt><dd>${s.heard.map(h => h.name.replace(/_/g,' ') + ' ' + h.p).join(', ')} <span style="color:var(--dim)">(a classifier's guess)</span></dd>` : ''}
    ${s.speed_change ? `<dt>speed</dt><dd>${s.speed_change.ratio}× faster ${s.speed_change.faster} in the shot</dd>` : ''}</dl>`;
  if (!i) { document.getElementById('cut').innerHTML = 'The film starts here.'; return; }
  const c = S.cuts[i-1], sd = c.sound || {};
  const sheet = S.sheets && S.sheets.cuts ? S.sheets.cuts[Math.floor((i-1)/8)] : null;
  document.getElementById('cut').innerHTML = `<div>${tags(c.techniques) || '<span class="tag low">plain cut</span>'}</div><p>${c.why}</p><dl>
    <dt>at</dt><dd class="mono">${fmt(c.t)} · frame ${c.frame}</dd>
    <dt>out</dt><dd>${cam(c.out)}</dd><dt>in</dt><dd>${cam(c.in)}</dd>
    <dt>shape</dt><dd class="mono">light map ${c.shape.light} · outlines ${c.shape.edge} · colour step ${c.light.colour}</dd>
    ${c.eye ? `<dt>eye</dt><dd class="mono">${c.eye.out.x}, ${c.eye.out.y} → ${c.eye.in.x}, ${c.eye.in.y} (${c.eye.apart} apart)</dd>` : ''}
    ${sd.onset != null ? `<dt>sound</dt><dd class="mono">nearest hit ${Math.round(sd.onset*1000)} ms (${sd.onset_band}${sd.strong ? ', strong' : ''}) · nearest beat ${sd.beat != null ? Math.round(sd.beat*1000) + ' ms' : '–'} · level step ${sd.level_step ?? '–'} dB</dd>` : ''}
    <dt>found by</dt><dd class="mono">${c.found_by.why} (likeness ${c.found_by.same}, colour ${c.found_by.colour})</dd>
    ${sheet ? `<dt>frames</dt><dd><a href="sheets/${sheet}" target="_blank">contact sheet</a></dd>` : ''}</dl>`;
  document.querySelectorAll('#cut .tag[data-id]').forEach(t => t.onclick = () => { pick = t.dataset.id; renderFilters(); draw(); });
}
const cv = document.getElementById('tl'), g = cv.getContext('2d');
function view() { const span = +document.getElementById('span').value || rd.to_s; let a = Math.max(0, v.currentTime - span/2); if (a + span > rd.to_s) a = Math.max(0, rd.to_s - span); return [a, Math.min(span, rd.to_s)]; }
function draw() {
  const W = cv.width = cv.clientWidth * devicePixelRatio, H = cv.height = 300 * devicePixelRatio, d = devicePixelRatio;
  const [a, span] = view(), X = t => (t - a) / span * W;
  g.clearRect(0,0,W,H); g.font = `${11*d}px ui-monospace,Menlo,monospace`; g.textBaseline = 'top';
  const lanes = {shots:[0,34], cuts:[36,26], move:[66,70], sound:[140,90], beats:[232,22], ruler:[258,40]};
  for (const s of S.shots) { if (s.end_t < a || s.t > a + span) continue; g.fillStyle = KIND[s.time.kind]; g.fillRect(X(s.t), 0, Math.max(1, X(s.end_t) - X(s.t) - 1), lanes.shots[1]*d);
    if (X(s.end_t) - X(s.t) > 26*d) { g.fillStyle = '#0b1016'; g.fillText(s.index, X(s.t) + 3*d, 3*d); } }
  S.cuts.forEach(c => { if (c.t < a || c.t > a + span) return; const has = pick && c.techniques.some(f => f.id === pick);
    g.fillStyle = has ? '#7fd1a1' : c.techniques.length ? '#b8cde2' : '#4a5b6c'; const h = Math.min(4 + c.techniques.length * 5, 24);
    g.fillRect(X(c.t) - (has ? 2*d : 1*d), (lanes.cuts[0] + 24 - h)*d, has ? 4*d : 2*d, h*d); });
  if (pick) S.found.filter(f => f.id === pick).forEach(f => { g.fillStyle = '#7fd1a1'; g.fillRect(X(f.t), lanes.cuts[0]*d, 3*d, 24*d); });
  const curve = (arr, lane, lo, hi, colour, fill) => { if (!arr) return; const [y0, h] = lanes[lane]; const f0 = Math.max(0, Math.floor(a*fps)), f1 = Math.min(arr.length, Math.ceil((a+span)*fps));
    g.beginPath(); for (let f = f0; f < f1; f++) { const y = (y0 + h - (Math.max(lo, Math.min(hi, arr[f])) - lo) / (hi - lo) * h) * d; f === f0 ? g.moveTo(X(f/fps), y) : g.lineTo(X(f/fps), y); }
    if (fill) { g.lineTo(X(f1/fps), (y0+h)*d); g.lineTo(X(f0/fps), (y0+h)*d); g.fillStyle = colour; g.fill(); } else { g.strokeStyle = colour; g.lineWidth = 1.2*d; g.stroke(); } };
  g.fillStyle = '#16202b'; g.fillRect(0, lanes.move[0]*d, W, lanes.move[1]*d); g.fillRect(0, lanes.sound[0]*d, W, lanes.sound[1]*d);
  g.strokeStyle = '#2c3a49'; g.beginPath(); g.moveTo(0, (lanes.move[0] + 35)*d); g.lineTo(W, (lanes.move[0] + 35)*d); g.stroke();
  curve(C.speed, 'move', 0, 1.5, 'rgba(184,205,226,.35)', true); curve(C.zoom, 'move', -1.2, 1.2, '#f0b35a'); curve(C.pan, 'move', -1.5, 1.5, '#7fd1a1');
  curve(C.level, 'sound', -50, 0, 'rgba(117,149,181,.5)', true); curve(C.hits, 'sound', 0, 1, '#e3e9f0');
  if (S.sound) S.sound.beats.forEach((b, i) => { if (b < a || b > a + span) return; g.fillStyle = `rgba(240,179,90,${0.25 + 0.75 * (S.sound.beat_support[i]||0)})`; g.fillRect(X(b), lanes.beats[0]*d, 2*d, lanes.beats[1]*d); });
  g.fillStyle = '#9fb0c2'; const step = span > 60 ? 10 : span > 15 ? 2 : span > 5 ? 1 : 0.25;
  for (let t = Math.ceil(a/step)*step; t < a + span; t += step) { g.fillRect(X(t), lanes.ruler[0]*d, 1, 6*d); g.fillText(fmt(t), X(t) + 3*d, (lanes.ruler[0] + 8)*d); }
  g.fillStyle = '#9fb0c2'; g.fillText('move: speed (fill), pan (green), zoom (amber)', 4*d, (lanes.move[0] + 2)*d); g.fillText('sound: level (fill), hits (white)', 4*d, (lanes.sound[0] + 2)*d); g.fillText('beats (brighter = better supported)', 4*d, (lanes.beats[0] + 5)*d);
  g.fillStyle = '#ff5b5b'; g.fillRect(X(v.currentTime) - d, 0, 2*d, H);
}
cv.onclick = e => { const r = cv.getBoundingClientRect(), [a, span] = view(); seek(a + (e.clientX - r.left) / r.width * span); };
document.getElementById('span').onchange = draw;
document.getElementById('legend').innerHTML = Object.entries(KIND).map(([k, c]) => `<span><span class="sw" style="background:${c}"></span>${k}</span>`).join('');
function tick() { if (loopCut && !v.paused) { const i = shotAt(v.currentTime), c = S.shots[i].t; const near = (v.currentTime - c < 1.0 && i) ? c : (i + 1 < S.shots.length ? S.shots[i+1].t : c);
    if (v.currentTime > near + 0.8) seek(near - 0.8); }
  renderNow(); draw(); requestAnimationFrame(tick); }
renderList(); renderFilters(); tick();
window.addEventListener('keydown', e => { if (e.target.tagName === 'SELECT') return; if (e.key === 'ArrowRight') { document.getElementById(e.shiftKey ? 'nextcut' : 'fwd').click(); e.preventDefault(); } if (e.key === 'ArrowLeft') { document.getElementById(e.shiftKey ? 'prevcut' : 'back').click(); e.preventDefault(); } if (e.key === ' ') { v.paused ? v.play() : v.pause(); e.preventDefault(); } });
</script></body></html>
"""


def write(study: dict, film_path: str, folder: Path) -> Path:
    data = dict(study)
    data["_video"] = os.path.relpath(film_path, folder)
    (folder / "study.js").write_text("window.STUDY = " + json.dumps(data) + ";\n")
    page = folder / "viewer.html"
    page.write_text(PAGE)
    return page


class _Ranged(SimpleHTTPRequestHandler):
    """Static files with byte ranges, so a browser can scrub the film."""

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_response(302); self.send_header("Location", "/study/viewer.html"); self.end_headers()
            return
        super().do_GET()

    def send_head(self):
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not rng or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        try:
            a, b = rng.replace("bytes=", "").split("-")[:2]
            start = int(a) if a else max(size - int(b), 0)
            end = min(int(b), size - 1) if a and b else size - 1
        except ValueError:
            return super().send_head()
        if start >= size:
            self.send_error(416)
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._left = end - start + 1
        return f

    def copyfile(self, source, outputfile):
        left = getattr(self, "_left", None)
        if left is None:
            return super().copyfile(source, outputfile)
        while left > 0:
            chunk = source.read(min(64 * 1024, left))
            if not chunk:
                break
            outputfile.write(chunk)
            left -= len(chunk)
        self._left = None

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


def serve(film_folder: Path, port: int = 8799) -> None:
    """Serve one film's private folder on this machine only."""
    srv = ThreadingHTTPServer(("127.0.0.1", port), partial(_Ranged, directory=str(film_folder)))
    print(f"Film study viewer: http://127.0.0.1:{port}/study/viewer.html   (Ctrl-C to stop)")
    srv.serve_forever()
