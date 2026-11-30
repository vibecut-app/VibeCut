"""The tutorial records drawn as a replay: an editor's session, in motion.

sarah, 2026-11-24: "i want to see the cuts in motion". A record
(taste/tutorial.py) says when each clip played in the editor's preview,
which of its seconds showed each time, what was kept and where it went in
the finished vlog. This page plays that back as three lanes, the way an
editor's timeline reads: the recording along the top, each clip on its
own clock in the middle (lighting up as it plays, a look at a time), and
the finished vlog along the bottom, filled shot by shot as the kept parts
fly down into it in the vlog's order. Make's rule's window for the same
clip sits dashed beside the editor's, and the scorer's (once trusted)
dotted.

Numbers only, like the records: no frame, word or sound of anyone's
video is drawn. A recording with a link gets a "watch" link at the
moment each clip was first played, to the creator's own video.

    python -m taste.tutorial show [<id> ...]     # -> taste/tutorials/replay.html
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from . import tutorial as T


def _r(x, nd: int = 2):
    return None if x is None else round(float(x), nd)


def session(rec: dict, model: dict | None = None) -> dict | None:
    """One record -> what the page draws; None for a recording that
    wasn't read."""
    if rec.get("error") or not rec.get("clips"):
        return None
    trusted = bool(model and model.get("trusted") and model.get("w"))
    rows = []
    for cl in rec["clips"]:
        L = float(cl["length"])
        g = cl.get("grid") or {}
        R = T.readings(g.get("motion") or [], g.get("subject") or [], g.get("edge") or [], 0.0, L)
        wins = []
        for k in cl["kept"]:
            a, b = float(k["in"]), float(k["out"])
            w = b - a
            rule = T.rule_start(R, w) if R is not None and L - w >= 0 else None
            mine = T.pick(R, w, 0.0, L, rule, model) if trusted and rule is not None else None
            wins.append({"in": _r(a), "out": _r(b), "shot": k.get("shot"), "speed": k.get("speed"),
                         "steady": bool(k.get("steady", True)), "cut_off": bool(k.get("cut_off")),
                         "rule": None if rule is None else [_r(rule), _r(rule + w)],
                         "model": None if mine is None else [_r(mine), _r(mine + w)]})
        rows.append({"key": cl["playback"], "kept": True, "length": _r(L), "first": _r(T.first_look(cl)),
                     "looks": _looks(cl, L), "windows": wins})
    for d in rec.get("dropped") or []:
        L = float(d["length"])
        rows.append({"key": d["playback"], "kept": False, "length": _r(L), "first": _r(T.first_look(d)),
                     "looks": _looks(d, L), "windows": []})
    rows.sort(key=lambda x: x["first"])
    for n, row in enumerate(rows, 1):
        row["n"] = n
    num = {row["key"]: row["n"] for row in rows if row["kept"]}
    by_shot = {w["shot"]: (row["n"], w) for row in rows for w in row["windows"]}
    shots = []
    for k, s in enumerate(rec.get("shots") or []):
        n, w = by_shot.get(k, (num.get(s.get("playback")), None))
        shots.append({"a": _r(s["a"]), "b": _r(s["b"]), "clip": n,
                      "in": None if w is None else w["in"], "out": None if w is None else w["out"]})
    fin = rec.get("final") or {}
    o = T.order_of(rec)
    return {"id": rec.get("id"), "creator": rec.get("creator") or "", "app": rec.get("app") or "",
            "url": rec.get("url") or "", "read_s": _r(rec.get("read_s") or rec.get("duration")),
            "rate": rec.get("rate"), "final": {"source": fin.get("source"), "t0": fin.get("t0"), "t1": fin.get("t1")},
            "vlog_s": _r(max([s["b"] for s in shots] or [0.0])), "clips": rows, "shots": shots,
            "in_order": o["in_order"], "opens_late": o["opens_late"], "returns": o["returns"],
            "note": rec.get("note") or ""}


def _looks(cl: dict, L: float) -> list[dict]:
    out = []
    for lk in cl.get("looks") or [{"t0": cl.get("t0"), "t1": cl.get("t1"), "in": 0.0, "out": L}]:
        a = 0.0 if lk.get("in") is None else float(lk["in"])
        b = L if lk.get("out") is None else float(lk["out"])
        out.append({"t0": _r(lk["t0"]), "t1": _r(lk["t1"]), "in": _r(max(0.0, a)), "out": _r(min(L, b)),
                    "timeline": bool(lk.get("timeline"))})
    return out


def page(recs: list[dict], model: dict | None = None, bare: bool = False) -> str:
    """The replay page for these records. `bare`: without the document's
    own <!doctype>/<head>/<body> (a host that wraps it adds them)."""
    data = [s for s in (session(r, model) for r in recs) if s]
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    body = TEMPLATE.replace("/*DATA*/[]", blob)
    if bare:
        return body
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
            "</head>\n<body>\n" + body + "\n</body>\n</html>\n")


def write(recs: list[dict], path: Path, model: dict | None = None, bare: bool = False) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page(recs, model, bare))
    return path


TEMPLATE = r"""<title>How Editors Cut</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,500;1,500&display=swap">
<style>
/* Layout: an editor's timeline read top to bottom -- the recording, each clip on its own clock, the finished vlog. */
:root {
  --bg: #f3f5f8; --panel: #ffffff; --ink: #18202c; --muted: #586274; --line: #d6dce5; --accent: #2f63a8;
  --c0: #c0523a; --c1: #2c7a6b; --c2: #a88300; --c3: #5558c4; --c4: #a04379; --c5: #357fa6; --c6: #66852b; --c7: #bf7629;
  --display: "EB Garamond", Garamond, "Times New Roman", serif;
  --sans: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Inter, Arial, sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0e1116; --panel: #151a21; --ink: #e5e9ef; --muted: #98a1b0; --line: #2a313b; --accent: #9cc3ff;
    --c0: #ee8a70; --c1: #5ec3ae; --c2: #e0bd4f; --c3: #9da0f2; --c4: #dd80b6; --c5: #77b9de; --c6: #a8c564; --c7: #eca660;
    color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --bg: #0e1116; --panel: #151a21; --ink: #e5e9ef; --muted: #98a1b0; --line: #2a313b; --accent: #9cc3ff;
  --c0: #ee8a70; --c1: #5ec3ae; --c2: #e0bd4f; --c3: #9da0f2; --c4: #dd80b6; --c5: #77b9de; --c6: #a8c564; --c7: #eca660;
  color-scheme: dark;
}
[hidden] { display: none !important; }
body { margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.5 var(--sans); }
.wrap { max-width: 980px; margin: 0 auto; padding-block: 28px 48px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px));
  display: grid; gap: 22px; }
header { display: grid; gap: 6px; }
.eyebrow { margin: 0; font-size: 12px; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
h1 { margin: 0; font: 500 clamp(28px, 5vw, 40px)/1.1 var(--display); text-wrap: balance; }
h1 em { font-style: italic; }
h2 { margin: 0; font: 500 22px/1.2 var(--display); }
.meta, .summary, .note { margin: 0; color: var(--muted); max-width: 68ch; }
.summary { color: var(--ink); }
.note { font-size: 13px; }
.pick { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 13px; color: var(--muted); }
select, button { font: inherit; color: var(--ink); background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 6px 10px; }
button { cursor: pointer; font-weight: 600; }
button:focus-visible, select:focus-visible, input:focus-visible, a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.player { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 16px; display: grid; gap: 14px; min-width: 0; }
.controls { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.controls input[type=range] { flex: 1 1 200px; accent-color: var(--accent); min-width: 0; }
.clock { font-variant-numeric: tabular-nums; font-size: 13px; color: var(--muted); min-width: 0; }
.phase { margin: 0; font-size: 14px; min-height: 1.5em; }
.stage { position: relative; display: grid; gap: 14px; }
.lane { display: grid; gap: 4px; }
.lane-head { display: flex; justify-content: space-between; gap: 8px; font-size: 12px; color: var(--muted); letter-spacing: .04em; text-transform: uppercase; }
.lane-head b { font-weight: 600; color: var(--ink); text-transform: none; letter-spacing: 0; font-variant-numeric: tabular-nums; }
.track { position: relative; height: 18px; background: color-mix(in srgb, var(--line) 55%, transparent); border-radius: 3px; }
.track.tall { height: 30px; }
.track span { position: absolute; top: 0; bottom: 0; }
.head { width: 2px; background: var(--ink); top: -3px !important; bottom: -3px !important; }
.final { border: 1.5px solid var(--ink); border-radius: 3px; background: transparent; box-sizing: border-box; }
.clips { display: grid; gap: 10px; }
.row { display: grid; gap: 3px; transition: opacity .3s; }
.row.later { opacity: .32; }
.row-head { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; font-size: 13px; }
.row-head .name { font-weight: 600; }
.row-head .dim { color: var(--muted); font-variant-numeric: tabular-nums; }
.row-head a { color: var(--accent); }
.tag { font-size: 11px; letter-spacing: .05em; text-transform: uppercase; color: var(--muted); border: 1px solid var(--line); border-radius: 4px; padding: 0 5px; }
.clockbox { position: relative; height: 16px; }
.clockbox .clipbar { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 3px; background: color-mix(in srgb, var(--line) 55%, transparent); }
.clipbar span { position: absolute; top: 0; bottom: 0; }
.seen { background: var(--hue); opacity: .28; }
.seen.tl { opacity: .16; }
.cursor { width: 2px; background: var(--hue); top: -3px !important; bottom: -3px !important; }
.kept { background: var(--hue); border-radius: 2px; }
.rule { border: 1.5px dashed var(--ink); border-radius: 2px; box-sizing: border-box; top: -3px !important; bottom: -3px !important; }
.model { border: 2px dotted var(--accent); border-radius: 2px; box-sizing: border-box; top: -5px !important; bottom: -5px !important; }
.slot { border: 1px dashed var(--line); box-sizing: border-box; }
.shot { background: var(--hue); color: var(--bg); font: 600 11px/30px var(--sans); text-align: center; overflow: hidden; border-right: 1px solid var(--panel); box-sizing: border-box; }
.shot.lost { background: transparent; border: 1px dashed var(--muted); color: var(--muted); }
.fly { position: absolute; background: var(--hue); border-radius: 2px; pointer-events: none; z-index: 2; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 12px; color: var(--muted); }
.legend i { display: inline-block; width: 18px; height: 10px; vertical-align: -1px; margin-right: 5px; border-radius: 2px; }
.legend .l-seen { background: var(--c5); opacity: .3; }
.legend .l-kept { background: var(--c5); }
.legend .l-rule { border: 1.5px dashed var(--ink); box-sizing: border-box; }
.legend .l-model { border: 2px dotted var(--accent); box-sizing: border-box; }
.legend label { display: inline-flex; gap: 6px; align-items: center; color: var(--ink); }
.tablebox { overflow-x: auto; min-width: 0; }
table { border-collapse: collapse; width: 100%; font-size: 13px; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 6px 10px 6px 0; border-bottom: 1px solid var(--line); white-space: nowrap; }
th { font-weight: 600; color: var(--muted); font-size: 12px; }
td.sw i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; background: var(--hue); margin-right: 6px; }
footer { font-size: 12px; color: var(--muted); max-width: 68ch; }
@media (prefers-reduced-motion: reduce) { .row { transition: none; } }
</style>

<main class="wrap">
  <header>
    <p class="eyebrow">VibeCut · learning from editors at work</p>
    <h1 id="title">How an editor <em>cut</em> their vlog</h1>
    <p class="meta" id="meta"></p>
    <p class="summary" id="summary"></p>
    <p class="note" id="note" hidden></p>
    <div class="pick" id="pickbox" hidden><label for="pick">Recording</label><select id="pick"></select></div>
  </header>

  <section class="player" aria-label="Replay">
    <div class="controls">
      <button id="play" type="button">Play the session</button>
      <input id="scrub" type="range" min="0" max="1000" value="1000" aria-label="Where in the replay">
      <span class="clock" id="clock"></span>
    </div>
    <p class="phase" id="phase"></p>
    <div class="stage" id="stage">
      <div class="lane">
        <div class="lane-head"><span>The recording</span><b id="reclen"></b></div>
        <div class="track" id="rec"></div>
      </div>
      <div class="lane">
        <div class="lane-head"><span>Each clip, on its own clock</span><b id="cliplen"></b></div>
        <div class="clips" id="clips"></div>
      </div>
      <div class="lane">
        <div class="lane-head"><span>The finished vlog</span><b id="vloglen"></b></div>
        <div class="track tall" id="vlog"></div>
      </div>
    </div>
    <div class="legend">
      <span><i class="l-seen"></i>played</span>
      <span><i class="l-kept"></i>kept</span>
      <label for="showrule"><input type="checkbox" id="showrule" checked><i class="l-rule"></i>where Make's rule would cut</label>
      <span id="modelkey" hidden><i class="l-model"></i>where the learnt scorer would cut</span>
    </div>
  </section>

  <section aria-label="Clip by clip" style="display:grid;gap:10px">
    <h2>Clip by clip</h2>
    <div class="tablebox"><table id="table"></table></div>
  </section>

  <footer>Numbers only. Each line is read from the screen recording by VibeCut's tutorial reader: when a clip
  played in the editor's preview, which of its seconds showed, what ended up in the finished vlog. No frame,
  word or sound of the recording is kept or drawn. Times on a clip's clock start where the editor first
  played it, which may not be where it was filmed from.</footer>
</main>

<script id="data" type="application/json">/*DATA*/[]</script>
<script>
(function () {
  const DATA = JSON.parse(document.getElementById("data").textContent || "[]");
  const $ = (id) => document.getElementById(id);
  const hue = (n) => "var(--c" + ((n - 1) % 8) + ")";
  const mmss = (s) => { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
  const secs = (s) => (s == null ? "-" : (+s).toFixed(1) + " s");
  const pct = (x, of) => (of > 0 ? (100 * x / of) : 0) + "%";
  const ease = (x) => (x < .5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2);
  const still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const at = (url, s) => url + (url.includes("?") ? "&" : "?") + "t=" + Math.floor(s) + (/youtu/.test(url) ? "s" : "");

  let S = null, U = 1, P1 = 1, P2 = 1, u = 0, playing = false, last = 0;
  const el = {};

  function span(parent, cls, left, width, styleHue) {
    const s = document.createElement("span");
    s.className = cls;
    s.style.left = left; s.style.width = width;
    if (styleHue) s.style.setProperty("--hue", styleHue);
    parent.appendChild(s);
    return s;
  }

  function load(i) {
    S = DATA[i];
    if (!S) return;
    const kept = S.clips.filter((c) => c.kept), left = S.clips.length - kept.length;
    const playedS = S.clips.reduce((a, c) => a + c.length, 0);
    const keptS = kept.reduce((a, c) => a + c.windows.reduce((b, w) => b + (w.out - w.in), 0), 0);
    $("title").innerHTML = "How " + esc(S.creator || "an editor") + " <em>cut</em> their vlog";
    $("meta").textContent = [S.app, "recording " + mmss(S.read_s),
      S.rate ? "editing shown at " + (1 / S.rate).toFixed(1).replace(/\.0$/, "") + "×" : "",
      S.final && S.final.source === "posted" ? "matched against the posted vlog" :
      S.final && S.final.source === "timeline" ? "the finished vlog read off the timeline playing through" :
      "the finished vlog as shown at " + mmss(S.final.t0)].filter(Boolean).join(" · ");
    const io = S.in_order || [], ordered = io.filter(Boolean).length;
    const near = [].concat(...kept.map((c) => c.windows.filter((w) => w.rule && w.steady && !w.cut_off)
      .map((w) => Math.abs(w.rule[0] - w.in) <= 0.5)));
    $("summary").textContent = "Played " + S.clips.length + " clip" + (S.clips.length === 1 ? "" : "s") +
      ", kept " + kept.length + (left ? " and left " + left + " out" : "") + ". Kept " + Math.round(keptS) +
      " of the " + Math.round(playedS) + " seconds played. " +
      (io.length ? ordered + " of " + io.length + " cuts in the vlog go in the order the clips were first played. " : "") +
      (S.returns ? S.returns + " clip" + (S.returns === 1 ? " comes" : "s come") + " back later. " : "") +
      (near.length ? "Make's rule starts within half a second of the editor on " + near.filter(Boolean).length +
        " of " + near.length + " parts." : "");
    $("note").hidden = !S.note; $("note").textContent = S.note || "";

    P1 = 16; P2 = Math.min(14, Math.max(4, 0.7 * S.shots.length)); U = P1 + P2 + 0.6;
    const maxL = Math.max(...S.clips.map((c) => c.length), 1);
    $("reclen").textContent = mmss(S.read_s);
    $("cliplen").textContent = "longest " + secs(maxL);
    $("vloglen").textContent = mmss(S.vlog_s);

    const rec = $("rec"); rec.innerHTML = "";
    el.ticks = [];
    S.clips.forEach((c) => c.looks.forEach((l) => {
      const s = span(rec, "seen", pct(l.t0, S.read_s), "0%", c.kept ? hue(c.n) : "var(--muted)");
      s.style.opacity = c.kept ? ".85" : ".5";
      el.ticks.push([s, l]);
    }));
    if (S.final && S.final.source === "shown") span(rec, "final", pct(S.final.t0, S.read_s), pct(S.final.t1 - S.final.t0, S.read_s));
    el.head = span(rec, "head", "0%", "2px");

    const box = $("clips"); box.innerHTML = "";
    el.rows = S.clips.map((c) => {
      const row = document.createElement("div");
      row.className = "row"; row.style.setProperty("--hue", c.kept ? hue(c.n) : "var(--muted)");
      const own = c.looks.filter((l) => !l.timeline).length, back = c.looks.length - own;
      const head = document.createElement("div"); head.className = "row-head";
      head.innerHTML = '<span class="name">Clip ' + c.n + '</span><span class="dim">' + secs(c.length) +
        " · played " + own + "×" + (back ? ", " + back + "× in the timeline" : "") + "</span>" +
        (c.kept ? "" : '<span class="tag">left out</span>') +
        (S.url ? '<a href="' + esc(at(S.url, c.first)) + '" target="_blank" rel="noopener">watch at ' + mmss(c.first) + "</a>" : "");
      const cb = document.createElement("div"); cb.className = "clockbox";
      const bar = document.createElement("div"); bar.className = "clipbar"; bar.style.width = pct(c.length, maxL);
      cb.appendChild(bar); row.appendChild(head); row.appendChild(cb); box.appendChild(row);
      const looks = c.looks.map((l) => [span(bar, "seen" + (l.timeline ? " tl" : ""), pct(l.in, c.length), "0%"), l]);
      const cursor = span(bar, "cursor", "0%", "2px");
      const wins = c.windows.map((w) => ({
        w, kept: span(bar, "kept", pct(w.in, c.length), pct(w.out - w.in, c.length)),
        rule: w.rule ? span(bar, "rule", pct(w.rule[0], c.length), pct(w.rule[1] - w.rule[0], c.length)) : null,
        model: w.model ? span(bar, "model", pct(w.model[0], c.length), pct(w.model[1] - w.model[0], c.length)) : null,
      }));
      return { c, row, bar, looks, cursor, wins };
    });
    $("modelkey").hidden = !S.clips.some((c) => c.windows.some((w) => w.model));

    const vl = $("vlog"); vl.innerHTML = "";
    el.shots = S.shots.map((s) => {
      const slot = span(vl, "slot", pct(s.a, S.vlog_s), pct(s.b - s.a, S.vlog_s));
      const shot = span(vl, "shot" + (s.clip ? "" : " lost"), pct(s.a, S.vlog_s), pct(s.b - s.a, S.vlog_s), s.clip ? hue(s.clip) : null);
      shot.textContent = s.clip ? s.clip : "?";
      shot.title = s.clip ? "Clip " + s.clip + ", " + secs(s.in) + " to " + secs(s.out) + " of it" : "not found in what was played";
      return { s, slot, shot };
    });
    if (el.fly) el.fly.remove();
    el.fly = document.createElement("span"); el.fly.className = "fly"; el.fly.hidden = true;
    $("stage").appendChild(el.fly);

    table();
    u = U; render();
  }

  function table() {
    const span2 = (a, b) => (+a).toFixed(1) + " to " + (+b).toFixed(1) + " s";
    const rows = ["<tr><th>Clip</th><th>Played</th><th>Length</th><th>The editor kept</th><th>Make's rule would keep</th><th>Start apart</th></tr>"];
    S.clips.forEach((c) => {
      const own = c.looks.filter((l) => !l.timeline).length;
      if (!c.windows.length) {
        rows.push('<tr style="--hue:var(--muted)"><td class="sw"><i></i>' + c.n + "</td><td>" + own + "×</td><td>" + secs(c.length) + "</td><td>nothing, left out</td><td></td><td></td></tr>");
        return;
      }
      c.windows.forEach((w, j) => {
        const d = w.rule ? Math.abs(w.rule[0] - w.in) : null;
        rows.push('<tr style="--hue:' + hue(c.n) + '"><td class="sw">' + (j ? "" : "<i></i>" + c.n) + "</td><td>" + (j ? "" : own + "×") +
          "</td><td>" + (j ? "" : secs(c.length)) + "</td><td>" + span2(w.in, w.out) + (w.steady ? "" : ", played at " + w.speed + "×") +
          "</td><td>" + (w.rule ? span2(w.rule[0], w.rule[1]) : "-") + "</td><td>" + (d == null ? "-" : d.toFixed(1) + " s") + "</td></tr>");
      });
    });
    $("table").innerHTML = rows.join("");
  }

  function esc(s) { return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]); }

  function render() {
    if (!S) return;
    const t = Math.min(u, P1) / P1 * S.read_s;
    const n = S.shots.length, d = P2 / Math.max(n, 1);
    const k = u < P1 ? -1 : Math.min(n - 1, Math.floor((u - P1) / d));
    el.head.style.left = pct(t, S.read_s);
    el.ticks.forEach(([s, l]) => { s.style.width = t <= l.t0 ? "0%" : pct(Math.min(t, l.t1) - l.t0, S.read_s); });

    let playingNow = null;
    el.rows.forEach((r) => {
      r.row.classList.toggle("later", r.c.first > t + 1e-6);
      let cur = null;
      r.looks.forEach(([s, l]) => {
        const f = t <= l.t0 ? 0 : t >= l.t1 ? 1 : (t - l.t0) / Math.max(l.t1 - l.t0, 1e-6);
        s.style.width = pct((l.out - l.in) * f, r.c.length);
        if (f > 0 && f < 1) cur = l.in + (l.out - l.in) * f;
      });
      r.cursor.hidden = cur == null;
      if (cur != null) { r.cursor.style.left = pct(cur, r.c.length); playingNow = r.c; }
      const show = $("showrule").checked && u >= U - 1e-6;
      r.wins.forEach((x) => {
        x.kept.hidden = !(x.w.shot != null && x.w.shot <= k && u >= P1);
        if (x.rule) x.rule.hidden = !show;
        if (x.model) x.model.hidden = !show;
      });
    });

    el.fly.hidden = true;
    el.shots.forEach((x, j) => {
      const s0 = P1 + j * d, land = s0 + 0.85 * d;
      x.shot.hidden = u < land;
      x.slot.hidden = u < P1;
      if (!still && u >= s0 && u < land && x.s.clip) {
        const r = el.rows.find((r) => r.c.n === x.s.clip);
        const w = r && r.wins.find((y) => y.w.shot === j);
        if (w) {
          const box = $("stage").getBoundingClientRect(), a = w.kept.getBoundingClientRect(), b = x.slot.getBoundingClientRect();
          const f = ease((u - s0) / (land - s0));
          const lerp = (p, q) => p + (q - p) * f;
          Object.assign(el.fly.style, { left: lerp(a.left, b.left) - box.left + "px", top: lerp(a.top, b.top) - box.top + "px",
            width: lerp(a.width, b.width) + "px", height: lerp(a.height, b.height) + "px" });
          el.fly.style.setProperty("--hue", hue(x.s.clip));
          el.fly.hidden = false;
        }
      }
    });

    $("scrub").value = Math.round(1000 * u / U);
    if (u < P1) {
      $("clock").textContent = mmss(t) + " of " + mmss(S.read_s);
      $("phase").textContent = playingNow ? "Playing clip " + playingNow.n + (playingNow.kept ? "" : ", which won't make the cut") :
        (S.final && S.final.source === "shown" && t >= S.final.t0 && t <= S.final.t1) ? "The finished vlog, shown in the recording" :
        "Between clips";
    } else if (u < U - 1e-6) {
      const x = S.shots[Math.max(k, 0)];
      $("clock").textContent = "shot " + (k + 1) + " of " + n;
      $("phase").textContent = "Putting the vlog together: shot " + (k + 1) + (x && x.clip ? " is clip " + x.clip + ", " + secs(x.in) + " to " + secs(x.out) + " of it" : " wasn't found in what played");
    } else {
      $("clock").textContent = "";
      $("phase").textContent = "The finished vlog: " + n + " shots from " + S.clips.filter((c) => c.kept).length + " clips. Press play to watch the session.";
    }
    $("play").textContent = playing ? "Pause" : u >= U - 1e-6 ? "Play the session" : "Play";
  }

  function tick(now) {
    if (!playing) return;
    u = Math.min(U, u + (now - last) / 1000); last = now;
    if (u >= U) playing = false;
    render();
    if (playing) requestAnimationFrame(tick);
  }

  $("play").addEventListener("click", () => {
    if (playing) { playing = false; render(); return; }
    if (u >= U - 1e-6) u = 0;
    playing = true; last = performance.now(); render(); requestAnimationFrame(tick);
  });
  $("scrub").addEventListener("input", (e) => { playing = false; u = U * (+e.target.value) / 1000; render(); });
  $("showrule").addEventListener("change", render);
  window.addEventListener("resize", render);

  if (DATA.length > 1) {
    $("pickbox").hidden = false;
    $("pick").innerHTML = DATA.map((s, i) => '<option value="' + i + '">' + esc(s.id + " · " + (s.creator || "") + (s.app ? " (" + s.app + ")" : "")) + "</option>").join("");
    $("pick").addEventListener("change", (e) => { playing = false; load(+e.target.value); });
  }
  if (!DATA.length) {
    $("summary").textContent = "No recording has been read yet. Run python -m taste.collect --only tutorials, then python -m taste.tutorial show.";
    $("play").disabled = true;
  } else load(0);
})();
</script>"""
