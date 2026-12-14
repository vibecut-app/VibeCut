// Creative assets, drawn (creative/assetDraw.ts) and registered
// (creative/registry.json). Each check has a control:
// - an asset is a pure function of time: the same moment draws the same
//   thing whatever was drawn before it, which is what lets an export render
//   frames in any order; outside its life it draws nothing at all;
// - in every frame shape and at every moment, every word stays inside the
//   frame, and the titles and subtitles inside the caption safe area;
// - a title too long for the measure gets smaller and stays inside it, where
//   a short one keeps its size;
// - an asset that points at something follows the point: move the point and
//   the mark moves with it by the same amount;
// - the export key: equal keys mean equal pictures (so one picture can serve
//   a held run), and the key changes while the asset is arriving;
// - what the registry tells a selector (defaults, lives, colours, cost) is
//   what the drawing code actually does.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { ASSET_IDS, COLLECTIONS, DEFAULTS, FRAMEWIDE, LIFE, assetKey, drawAsset, picturesFor } from './creative/assetDraw.ts'
import type { AssetId } from './creative/assetDraw.ts'
import { safe } from './overlayDraw.ts'

type Pt = [number, number]
type Call = { op: string; pts: Pt[]; text?: string; px?: number; style?: string }

// A canvas that remembers where everything landed, through every transform.
function recorder() {
  let m = [1, 0, 0, 1, 0, 0]
  const stack: number[][] = []
  const calls: Call[] = []
  const state: Record<string, unknown> = { font: '10px x', letterSpacing: '0px', textAlign: 'left', textBaseline: 'alphabetic', fillStyle: '', strokeStyle: '', globalAlpha: 1, lineWidth: 1 }
  const at = (x: number, y: number): Pt => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]
  const px = () => Number(/([\d.]+)px/.exec(String(state.font))?.[1] ?? 10)
  const ls = () => parseFloat(String(state.letterSpacing)) || 0
  const width = (s: string) => s.length * px() * 0.5 + Math.max(0, s.length - 1) * ls()
  const mul = (a: number, b: number, c: number, d: number, e: number, f: number) => {
    m = [m[0] * a + m[2] * b, m[1] * a + m[3] * b, m[0] * c + m[2] * d, m[1] * c + m[3] * d, m[0] * e + m[2] * f + m[4], m[1] * e + m[3] * f + m[5]]
  }
  const note = (op: string, pts: Pt[], text?: string) => calls.push({ op, pts: pts.map(([x, y]) => at(x, y)), text, px: px(), style: String(op === 'line' ? state.strokeStyle : state.fillStyle) })
  const own: Record<string, (...a: never[]) => unknown> = {
    save: () => { stack.push([...m]) },
    restore: () => { m = stack.pop() ?? [1, 0, 0, 1, 0, 0] },
    translate: (x: number, y: number) => mul(1, 0, 0, 1, x, y),
    scale: (a: number, b: number) => mul(a, 0, 0, b, 0, 0),
    rotate: (r: number) => mul(Math.cos(r), Math.sin(r), -Math.sin(r), Math.cos(r), 0, 0),
    transform: (a: number, b: number, c: number, d: number, e: number, f: number) => mul(a, b, c, d, e, f),
    setTransform: (a: number, b: number, c: number, d: number, e: number, f: number) => { m = [a, b, c, d, e, f] },
    moveTo: (x: number, y: number) => note('move', [[x, y]]),
    lineTo: (x: number, y: number) => note('line', [[x, y]]),
    arc: (x: number, y: number, r: number) => note('arc', [[x, y], [x + r, y]]),
    arcTo: (_a: number, _b: number, x: number, y: number) => note('line', [[x, y]]),
    rect: (x: number, y: number, w: number, h: number) => note('clip', [[x, y], [x + w, y + h]]),
    roundRect: (x: number, y: number, w: number, h: number) => note('box', [[x, y], [x + w, y + h]]),
    fillRect: (x: number, y: number, w: number, h: number) => note('rect', [[x, y], [x + w, y + h]]),
    strokeRect: (x: number, y: number, w: number, h: number) => note('rect', [[x, y], [x + w, y + h]]),
    measureText: (s: string) => ({ width: width(s) }),
    fillText: (s: string, x: number, y: number) => {
      if (!s.trim() || Number(state.globalAlpha) < 0.02) return
      const w = width(s), h = px()
      const x0 = state.textAlign === 'center' ? x - w / 2 : state.textAlign === 'right' ? x - w : x
      const y0 = state.textBaseline === 'middle' ? y - h / 2 : y - h * 0.8
      note('text', [[x0, y0], [x0 + w, y0], [x0, y0 + h], [x0 + w, y0 + h]], s)
    },
    createLinearGradient: () => ({ addColorStop() {} }),
  }
  const ctx = new Proxy(state, {
    get: (t, k: string) => (k in own ? own[k] : k in t ? t[k] : () => {}),
    set: (t, k: string, v) => { t[k] = v; return true },
  }) as unknown as CanvasRenderingContext2D
  return { ctx, calls }
}

const SHAPES: [string, number, number][] = [['tall', 1080, 1920], ['wide', 1920, 1080], ['square', 1080, 1080]]
function draw(id: AssetId, W: number, H: number, el: number, params: Record<string, unknown> | null = null, dur?: number) {
  const r = recorder()
  drawAsset(r.ctx, W, H, id, params as never, el, dur)
  return r.calls
}
const flat = (c: Call[]) => JSON.stringify(c)
const reg = JSON.parse(readFileSync(new URL('./creative/registry.json', import.meta.url), 'utf8')) as {
  collections: { id: string; colours: Record<string, string> }[]
  assets: { id: AssetId; collection: string; life_s: number; framewide: boolean; cost: { class: string; pictures: number }; params: { key: string; default: unknown }[] }[]
}

test('an asset is a pure function of time, and draws nothing outside its life', () => {
  for (const id of ASSET_IDS) {
    const d = LIFE[id]
    const once = draw(id, 1080, 1920, d * 0.31)
    draw(id, 1080, 1920, d * 0.9)                                 // something else in between
    assert.equal(flat(draw(id, 1080, 1920, d * 0.31)), flat(once), `${id} drew differently the second time`)
    assert.ok(once.length > 0, `${id} drew nothing in the middle of its life`)
    assert.equal(draw(id, 1080, 1920, -0.01).length, 0, `${id} drew before it began`)
    assert.equal(draw(id, 1080, 1920, d + 0.01).length, 0, `${id} drew after it ended`)
  }
  assert.equal(draw('nyc.billboard' as AssetId, 1080, 1920, 1).length, 0)
})

test('every word stays in the frame; titles and subtitles stay in the caption safe area', () => {
  const inSafe: AssetId[] = ['nyc.masthead', 'nyc.location', 'kr.subtitle', 'film.freeze']
  for (const id of ASSET_IDS) {
    for (const [shape, W, H] of SHAPES) {
      const s = safe(W, H)
      for (let k = 0.02; k < 1; k += 0.07) {
        for (const c of draw(id, W, H, LIFE[id] * k)) {
          if (c.op !== 'text') continue
          const xs = c.pts.map((p) => p[0]), ys = c.pts.map((p) => p[1])
          const box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]
          const where = `${id} ${shape} at ${(k * 100).toFixed(0)}%: "${c.text}" ${box.map((v) => Math.round(v))}`
          // a row rising from behind its mask is drawn below its place and cut off by the mask (which this
          // canvas doesn't model), so the masked titles are held to the frame once they have arrived
          const masked = id === 'nyc.masthead' || id === 'nyc.location'
          if (!masked || k > 0.55) assert.ok(box[0] >= -1 && box[1] >= -1 && box[2] <= W + 1 && box[3] <= H + 1, `outside the frame: ${where}`)
          // an entrance may start a row below its place (it rises into it), so the safe area is held once it has arrived
          if (inSafe.includes(id) && k > 0.6 && k < 0.8) {
            assert.ok(box[0] >= s.l - 2 && box[2] <= W - s.r + 2 && box[3] <= H - s.b + c.px! * 0.5, `outside the safe area: ${where}`)
          }
        }
      }
    }
  }
})

test('a title too long for the measure gets smaller and stays inside it; a short one keeps its size', () => {
  const W = 1080, H = 1920, s = safe(W, H)
  const size = (title: string) => {
    const rows = draw('nyc.masthead', W, H, 2.6, { title }).filter((c) => c.op === 'text' && c.px! > 60)
    for (const c of rows) assert.ok(Math.max(...c.pts.map((p) => p[0])) <= W - s.r + 2, `"${c.text}" runs past the margin`)
    return { px: rows[0].px!, rows: rows.length }
  }
  const short = size('Sunday'), long = size('The very long and winding Sunday we spent walking the whole of the city')
  assert.equal(short.rows, 1)
  assert.ok(long.rows <= 3, `${long.rows} rows`)
  assert.ok(long.px < short.px * 0.8, `long title ${long.px}px against ${short.px}px`)
})

test('an asset that points at something follows the point', () => {
  const W = 1080, H = 1920
  const a = { x: 0.3, y: 0.4 }, b = { x: 0.6, y: 0.7 }
  const centre = (calls: Call[], op: string) => {
    const pts = calls.filter((c) => c.op === op).map((c) => c.pts[0])
    return [pts.reduce((q, p) => q + p[0], 0) / pts.length, pts.reduce((q, p) => q + p[1], 0) / pts.length]
  }
  // the note's dot sits exactly on the point
  for (const p of [a, b]) {
    const dot = draw('kr.note', W, H, 2.2, { point: p }).find((c) => c.op === 'arc')!
    assert.ok(Math.hypot(dot.pts[0][0] - p.x * W, dot.pts[0][1] - p.y * H) < 1, 'the dot is not on the point')
  }
  // the circle is centred on it, and moves by as much as the point does
  const ca = centre(draw('genz.scribble', W, H, 1.4, { kind: 'circle', point: a }), 'line')
  const cb = centre(draw('genz.scribble', W, H, 1.4, { kind: 'circle', point: b }), 'line')
  assert.ok(Math.hypot(ca[0] - a.x * W, ca[1] - a.y * H) < 0.06 * W, `circle centre ${ca} for a point at ${[a.x * W, a.y * H]}`)
  assert.ok(Math.abs(cb[0] - ca[0] - (b.x - a.x) * W) < 0.04 * W && Math.abs(cb[1] - ca[1] - (b.y - a.y) * H) < 0.04 * W, 'the circle did not move with the point')
  // the arrow ends near the point, not on it, and not far away
  for (const p of [a, b]) {
    const lines = draw('genz.arrow', W, H, 1.6, { point: p }).filter((c) => c.op === 'line')
    const near = Math.min(...lines.map((c) => Math.hypot(c.pts[0][0] - p.x * W, c.pts[0][1] - p.y * H)))
    assert.ok(near > 0.03 * W && near < 0.16 * W, `the arrow's nearest stroke is ${Math.round(near)} px from the point`)
  }
  // the focus frame is only there when a point is given (control: none)
  const marks = (point: unknown) => draw('diary.viewfinder', W, H, 2.3, { point }).filter((c) => c.op === 'line').length
  assert.ok(marks(a) > marks(null), 'no focus frame was drawn for a point')
})

test('equal export keys mean equal pictures, and the key changes while an asset arrives', () => {
  for (const id of ASSET_IDS) {
    const d = LIFE[id], fps = 30
    const byKey = new Map<string, string>()
    for (let f = 0; f < Math.round(d * fps); f++) {
      const key = assetKey(id, null, f / fps, d, fps), pic = flat(draw(id, 1080, 1920, f / fps))
      if (byKey.has(key)) assert.equal(pic, byKey.get(key), `${id}: frame ${f} has key ${key} but a different picture`)
      else byKey.set(key, pic)
    }
    assert.notEqual(assetKey(id, null, 1 / fps, d), assetKey(id, null, 2 / fps, d), `${id}: the key holds still while it arrives`)
    assert.equal(assetKey(id, null, d + 1, d), '')
  }
  // a weave makes the border a stepped asset; without it, it holds (control)
  assert.ok(picturesFor('film.border', { weave: true }) > picturesFor('film.border', { weave: false }) * 2)
})

test('the registry says what the drawing code does', () => {
  assert.deepEqual(reg.assets.map((a) => a.id).sort(), [...ASSET_IDS].sort())
  for (const a of reg.assets) {
    assert.equal(a.life_s, LIFE[a.id], `${a.id}: life`)
    assert.equal(a.framewide, FRAMEWIDE.includes(a.id), `${a.id}: framewide`)
    assert.equal(a.cost.pictures, picturesFor(a.id, null, a.life_s), `${a.id}: pictures`)
    for (const q of a.params) assert.deepEqual(DEFAULTS[a.id][q.key] ?? null, q.default ?? null, `${a.id}.${q.key}: default`)
    assert.deepEqual(Object.keys(DEFAULTS[a.id]).sort(), a.params.map((q) => q.key).filter((k) => k in DEFAULTS[a.id]).sort(), `${a.id}: a default the registry does not list`)
  }
  for (const c of reg.collections) assert.deepEqual(c.colours, COLLECTIONS[c.id as keyof typeof COLLECTIONS].colours, `${c.id}: colours`)
  const share = (cls: string) => reg.assets.filter((a) => a.cost.class === cls).map((a) => a.cost.pictures / (a.life_s * 30))
  assert.ok(share('every_frame').every((x) => x >= 0.99) && share('held').every((x) => x < 0.9))
})
