// Motion designs, drawn (backend motion.py; the brief of 2026-12-14). A
// design arrives as a composition: plain data, a list of layers (words,
// hairlines, hand-drawn strokes, paper and tape, her own frames) each with
// one entrance from a fixed set of moves. This interprets it on any canvas:
// the preview over the player, the tiles in the tab and the export frames,
// through graphicDraw's drawGraphics, so what is watched is what is exported.
// Nothing is evaluated: an unknown layer or move draws nothing.
//
// Like every graphic, a design is a pure function of the time into it, so
// the export can draw any frame in any order. Sizes are shares of the
// frame's short side `u`; the block is kept inside the same safe area as the
// captions, unless it points at a spot on the picture.

import { safe } from './overlayDraw.ts'
import type { Graphic, MotionComp, MotionLayer } from './types'

type Ctx = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D
type Box = { id: string; x: number; y: number; w: number; h: number }

/** The bundled faces a design may use (motion.FACES): family, weight, style. */
export const FACES: Record<string, { family: string; weight: number; style: string }> = {
  'serif-italic': { family: 'VC Cormorant Garamond Italic', weight: 500, style: 'normal' },
  serif: { family: 'VC Playfair Display', weight: 400, style: 'italic' },
  'sans-light': { family: 'VC Inter', weight: 300, style: 'normal' },
  sans: { family: 'VC Montserrat', weight: 400, style: 'normal' },
  mono: { family: 'VC Courier Prime', weight: 400, style: 'normal' },
  hand: { family: 'VC Reenie Beanie', weight: 400, style: 'normal' },
  marker: { family: 'VC Caveat', weight: 700, style: 'normal' },
}
const FALLBACK: Record<string, string> = {
  'serif-italic': 'Georgia, serif', serif: 'Georgia, serif', 'sans-light': '"Helvetica Neue", sans-serif',
  sans: '"Helvetica Neue", sans-serif', mono: '"Courier New", monospace', hand: '"Bradley Hand", cursive', marker: '"Bradley Hand", cursive',
}
export const fontOf = (face: string, px: number) => {
  const f = FACES[face] ?? FACES.sans
  return `${f.style === 'italic' ? 'italic ' : ''}${f.weight} ${px}px "${f.family}", ${FALLBACK[face] ?? 'sans-serif'}`
}

export async function ensureMotionFonts(): Promise<void> {
  if (typeof document === 'undefined' || !document.fonts) return
  await Promise.all(Object.keys(FACES).map((k) => document.fonts.load(fontOf(k, 40)).catch(() => [])))
}

// ---- her frames: loaded once per URL, drawn when ready ------------------------

type Pic = HTMLImageElement | ImageBitmap
const PICS = new Map<string, Pic | 'loading' | 'failed'>()
const LOADING = new Map<string, Promise<void>>()   // one fetch per picture; every caller waits on the same one
const TRIES = 4   // a frame cut from a 4K clip on a busy Mac can time out once; ask again a little later
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))
async function fetchPic(src: string): Promise<Pic> {
  for (let i = 0; ; i++) {
    try {
      const r = await fetch(src)
      if (!r.ok) throw new Error(String(r.status))
      return await createImageBitmap(await r.blob())
    } catch (e) {
      if (i + 1 >= TRIES) throw e
      await wait(1500 * (i + 1))
    }
  }
}
function loadPic(src: string): Promise<void> {
  const have = PICS.get(src)
  if (have && have !== 'loading') return Promise.resolve()
  const busy = LOADING.get(src)
  if (busy) return busy
  PICS.set(src, 'loading')
  const p = fetchPic(src).then((bmp) => { PICS.set(src, bmp) })
    .catch(() => { PICS.set(src, 'failed') })
    .finally(() => { LOADING.delete(src) })
  LOADING.set(src, p)
  return p
}
/** Every frame the designs in `items` show, loaded (the export waits for this). */
export async function ensureMotionPictures(items: Graphic[]): Promise<void> {
  const srcs = new Set<string>()
  for (const g of items) for (const l of g.comp?.layers ?? []) if (l.t === 'photo' && l.src) srcs.add(l.src)
  await Promise.all([...srcs].map(loadPic))
}
/** For the live preview: start loading, and say when one lands so it redraws. */
export function warmPictures(items: Graphic[], ready: () => void): void {
  for (const g of items) for (const l of g.comp?.layers ?? []) {
    if (l.t === 'photo' && l.src && (!PICS.has(l.src) || PICS.get(l.src) === 'loading')) loadPic(l.src).then(ready)
  }
}

// ---- timing ---------------------------------------------------------------------

const clamp01 = (x: number) => Math.max(0, Math.min(1, x))
const out3 = (x: number) => 1 - (1 - clamp01(x)) ** 3
const out5 = (x: number) => 1 - (1 - clamp01(x)) ** 5
const in2 = (x: number) => clamp01(x) ** 2

/** When the last entrance has settled (seconds into the design, as built). */
export function settledAt(comp: MotionComp): number {
  return Math.max(0, ...comp.layers.map((l) => (l.in ? l.in.at + l.in.dur : 0)))
}

/** The design's clock: entrances squeeze on a short one, then the whole
 *  block fades out over its last `out` seconds. */
function clock(g: Graphic, t: number) {
  const comp = g.comp!
  const d = Math.max(0.01, g.shown_end - g.start)
  const el = t - g.start
  const intro = settledAt(comp)
  const k = intro > 0 ? Math.min(1, (d * 0.7) / intro) : 1
  const o = Math.min(comp.out ?? 0.5, d * 0.25)
  const gone = o > 0 ? in2(1 - clamp01((d - el) / o)) : 0
  return { el: el / k, alpha: 1 - gone }
}
const progress = (l: MotionLayer, el: number) => (l.in ? (l.in.dur > 0 ? clamp01((el - l.in.at) / l.in.dur) : el >= l.in.at ? 1 : 0) : 1)

// ---- layout -------------------------------------------------------------------------

const caseOf = (l: MotionLayer) => (l.case === 'upper' ? (l.text ?? '').toUpperCase() : l.case === 'lower' ? (l.text ?? '').toLowerCase() : (l.text ?? ''))
function track(ctx: Ctx, px: number) {
  if ('letterSpacing' in ctx) (ctx as { letterSpacing: string }).letterSpacing = `${px}px`
}
function textWidth(ctx: Ctx, l: MotionLayer, u: number) {
  const px = (l.size ?? 0.04) * u
  ctx.font = fontOf(l.face ?? 'sans', px)
  track(ctx, (l.track ?? 0) * px)
  const w = ctx.measureText(caseOf(l)).width
  track(ctx, 0)
  return w
}
/** The block's extent in u around the anchor: [x0, y0, x1, y1]. */
function extent(ctx: Ctx, comp: MotionComp, u: number): [number, number, number, number] {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity
  const add = (a: number, b: number, c: number, d: number) => { x0 = Math.min(x0, a); y0 = Math.min(y0, b); x1 = Math.max(x1, c); y1 = Math.max(y1, d) }
  for (const l of comp.layers) {
    if (l.t === 'text' && l.text) {
      const w = textWidth(ctx, l, u) / u, s = l.size ?? 0.04
      const a = l.align === 'center' ? (l.x ?? 0) - w / 2 : l.align === 'right' ? (l.x ?? 0) - w : (l.x ?? 0)
      add(a, (l.y ?? 0) - s * 0.85, a + w, (l.y ?? 0) + s * 0.3)
    } else if (l.t === 'line') add(Math.min(l.x1!, l.x2!), Math.min(l.y1!, l.y2!), Math.max(l.x1!, l.x2!), Math.max(l.y1!, l.y2!))
    else if (l.t === 'stroke') for (const [x, y] of l.pts ?? []) add(x, y, x, y)
    else if (l.t === 'dot') add((l.x ?? 0) - (l.r ?? 0), (l.y ?? 0) - (l.r ?? 0), (l.x ?? 0) + (l.r ?? 0), (l.y ?? 0) + (l.r ?? 0))
    else if (l.t === 'rect' || l.t === 'photo') {
      const pad = (l.border ?? 0) + 0.01
      const hw = (l.w ?? 0) / 2 + pad, hh = (l.h ?? 0) / 2 + pad + (l.foot ?? 0)
      add((l.x ?? 0) - hw, (l.y ?? 0) - hh, (l.x ?? 0) + hw, (l.y ?? 0) + hh)
    }
  }
  return x0 === Infinity ? [0, 0, 0, 0] : [x0, y0, x1, y1]
}

/** Where the anchor lands on the frame and how big the block is drawn:
 *  dragged by hand, else the design's own spot; a block wider or taller
 *  than the safe area is drawn smaller as a whole (its proportions are the
 *  design), and one not pinned to a point is moved inside the safe area. */
function origin(ctx: Ctx, g: Graphic, W: number, H: number, u0: number) {
  const comp = g.comp!
  const at = g.place ? { x: g.place.x, y: g.place.y } : comp.at
  let ox = at.x * W, oy = at.y * H
  const [x0, y0, x1, y1] = extent(ctx, comp, u0)
  const m0 = safe(W, H)
  let room = Math.min(1, (W - m0.l - m0.r) / Math.max(1e-6, (x1 - x0) * u0), (H - m0.t - m0.b) / Math.max(1e-6, (y1 - y0) * u0))
  if (comp.align === 'point' && !g.place) {
    // pinned to a spot: the tip stays on it, so the block shrinks until
    // what reaches out from the spot stays inside the safe area
    const fit = (space: number, reach: number) => (reach > 1e-6 ? Math.max(0, space) / (reach * u0) : 1)
    room = Math.min(room, fit(W - m0.r - ox, x1), fit(ox - m0.l, -x0), fit(H - m0.b - oy, y1), fit(oy - m0.t, -y0))
    room = Math.max(room, 0.35)
  }
  const u = u0 * room
  if (g.place) {   // dragged: its middle is where it was dropped
    ox -= ((x0 + x1) / 2) * u
    oy -= ((y0 + y1) / 2) * u
  }
  if (comp.align !== 'point') {
    const m = safe(W, H)
    const L = ox + x0 * u, R = ox + x1 * u, T = oy + y0 * u, B = oy + y1 * u
    if (R - L <= W - m.l - m.r + 0.5) ox += Math.max(0, m.l - L) - Math.max(0, R - (W - m.r))
    if (B - T <= H - m.t - m.b + 0.5) oy += Math.max(0, m.t - T) - Math.max(0, B - (H - m.b))
  }
  return { ox, oy, u, box: [x0, y0, x1, y1] as const }
}

// ---- drawing ------------------------------------------------------------------------

function shade(ctx: Ctx, u: number, on: boolean) {
  ctx.shadowColor = on ? 'rgba(0,0,0,0.5)' : 'rgba(0,0,0,0)'
  ctx.shadowBlur = on ? 0.02 * u : 0
  ctx.shadowOffsetX = 0
  ctx.shadowOffsetY = on ? 0.003 * u : 0
}

function drawText(ctx: Ctx, l: MotionLayer, x: number, y: number, u: number, p: number) {
  let s = caseOf(l)
  if (!s) return
  const px = (l.size ?? 0.04) * u
  const move = l.in?.move ?? 'none'
  const e = out3(p)
  ctx.save()
  ctx.translate(x, y)
  if (l.rotate) ctx.rotate((l.rotate * Math.PI) / 180)
  ctx.font = fontOf(l.face ?? 'sans', px)
  track(ctx, (l.track ?? 0) * px)
  ctx.textAlign = (l.align ?? 'left') as CanvasTextAlign
  ctx.textBaseline = 'alphabetic'
  ctx.fillStyle = l.ink ?? '#ffffff'
  shade(ctx, u, l.shade !== false)
  let a = 1, dy = 0, sc = 1
  if (move === 'fade') a = e
  else if (move === 'rise') { a = e; dy = (1 - out5(p)) * px * 0.5 }
  else if (move === 'stamp') { a = clamp01(p * 3); sc = 1 + 0.4 * (1 - e) }
  else if (move === 'type') s = s.slice(0, Math.ceil(s.length * p))
  else if (move === 'wipe') {
    const w = ctx.measureText(s).width
    const left = l.align === 'center' ? -w / 2 : l.align === 'right' ? -w : 0
    ctx.beginPath()
    ctx.rect(left - px * 0.2, -px * 1.4, (w + px * 0.4) * out3(p), px * 2.2)
    ctx.clip()
    a = clamp01(p * 4)
  }
  ctx.globalAlpha *= a
  if (sc !== 1) ctx.scale(sc, sc)
  if (s) ctx.fillText(s, 0, dy)
  track(ctx, 0)
  ctx.restore()
}

function pathLength(pts: [number, number][]) {
  let n = 0
  for (let i = 1; i < pts.length; i++) n += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
  return n
}
function drawStroke(ctx: Ctx, pts: [number, number][], l: MotionLayer, u: number, p: number) {
  if (pts.length < 2) return
  const draw = l.in?.move === 'draw'
  const total = pathLength(pts)
  let left = draw ? total * out3(p) : total
  ctx.save()
  ctx.strokeStyle = l.ink ?? '#ffffff'
  ctx.lineWidth = (l.w ?? 0.004) * u
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  shade(ctx, u, l.shade !== false)
  if (!draw && l.in) ctx.globalAlpha *= out3(p)
  ctx.beginPath()
  ctx.moveTo(pts[0][0], pts[0][1])
  let end = pts[0], dir: [number, number] = [1, 0]
  for (let i = 1; i < pts.length && left > 0; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i]
    const seg = Math.hypot(bx - ax, by - ay)
    const f = seg > 0 ? Math.min(1, left / seg) : 1
    end = [ax + (bx - ax) * f, ay + (by - ay) * f]
    if (seg > 0) dir = [(bx - ax) / seg, (by - ay) / seg]
    ctx.lineTo(end[0], end[1])
    left -= seg
  }
  ctx.stroke()
  if (l.head && (!draw || p > 0.92)) {
    // a pencil arrowhead: two short strokes back from the tip
    const h = 0.032 * u
    for (const turn of [0.5, -0.5]) {
      const c = Math.cos(Math.PI - turn), s = Math.sin(Math.PI - turn)
      const bx = dir[0] * c - dir[1] * s, by = dir[0] * s + dir[1] * c
      ctx.beginPath()
      ctx.moveTo(end[0], end[1])
      ctx.lineTo(end[0] + bx * h, end[1] + by * h)
      ctx.stroke()
    }
  }
  ctx.restore()
}

function drawRect(ctx: Ctx, l: MotionLayer, x: number, y: number, u: number, p: number) {
  const w = (l.w ?? 0) * u, h = (l.h ?? 0) * u
  ctx.save()
  ctx.translate(x, y)
  if (l.rotate) ctx.rotate((l.rotate * Math.PI) / 180)
  ctx.globalAlpha *= (l.op ?? 1) * (l.in ? out3(p) : 1)
  ctx.fillStyle = l.fill ?? '#efe6cf'
  ctx.beginPath()
  if (l.tex === 'tape') {
    // torn ends: a little zigzag at each short side
    const n = 5, z = h / n
    ctx.moveTo(-w / 2, -h / 2)
    ctx.lineTo(w / 2, -h / 2)
    for (let i = 0; i < n; i++) ctx.lineTo(w / 2 - (i % 2 ? 0 : z * 0.5), -h / 2 + (i + 0.5) * z)
    ctx.lineTo(w / 2, h / 2)
    ctx.lineTo(-w / 2, h / 2)
    for (let i = n - 1; i >= 0; i--) ctx.lineTo(-w / 2 + (i % 2 ? 0 : z * 0.5), -h / 2 + (i + 0.5) * z)
  } else {
    ctx.rect(-w / 2, -h / 2, w, h)
  }
  ctx.closePath()
  ctx.fill()
  if (l.stroke) { ctx.strokeStyle = l.stroke; ctx.lineWidth = (l.sw ?? 0.002) * u; ctx.stroke() }
  ctx.restore()
}

function drawPhoto(ctx: Ctx, l: MotionLayer, x: number, y: number, u: number, p: number) {
  const w = (l.w ?? 0.3) * u, h = (l.h ?? 0.3) * u
  const b = (l.border ?? 0) * u, foot = (l.foot ?? 0) * u
  const move = l.in?.move ?? 'none'
  const e = out3(p)
  ctx.save()
  ctx.translate(x, y)
  let rot = l.rotate ?? 0, sc = 1, a = 1
  if (move === 'drop') { rot = rot * (1.6 - 0.6 * e); sc = 1 + 0.08 * (1 - e); a = clamp01(p * 2.5) }
  else if (move === 'fade') a = e
  ctx.rotate((rot * Math.PI) / 180)
  ctx.scale(sc, sc)
  ctx.globalAlpha *= a
  if (move === 'wipe') {
    ctx.beginPath()
    ctx.rect(-w / 2 - b, -h / 2 - b, (w + 2 * b) * e, h + 2 * b + foot)
    ctx.clip()
  }
  if (b > 0 || foot > 0) {
    ctx.shadowColor = 'rgba(0,0,0,0.35)'
    ctx.shadowBlur = 0.02 * u
    ctx.shadowOffsetY = 0.006 * u
    ctx.fillStyle = l.paper ?? '#fbfaf7'
    ctx.fillRect(-w / 2 - b, -h / 2 - b, w + 2 * b, h + 2 * b + foot)
    ctx.shadowColor = 'rgba(0,0,0,0)'
    ctx.shadowBlur = 0
    ctx.shadowOffsetY = 0
  }
  const pic = l.src ? PICS.get(l.src) : undefined
  if (pic && pic !== 'loading' && pic !== 'failed') {
    // cover: her frame fills the window, cut at the long side's ends
    const pw = 'naturalWidth' in pic ? pic.naturalWidth : pic.width
    const ph = 'naturalHeight' in pic ? pic.naturalHeight : pic.height
    const k = Math.max(w / pw, h / ph)
    const sw = w / k, sh = h / k
    ctx.drawImage(pic, (pw - sw) / 2, (ph - sh) / 2, sw, sh, -w / 2, -h / 2, w, h)
  } else {
    // not loaded yet (or a gallery tile): the print's place, in a soft grey
    ctx.fillStyle = 'rgba(120,116,110,0.55)'
    ctx.fillRect(-w / 2, -h / 2, w, h)
  }
  ctx.restore()
}

/** One motion design at time t. Returns where it is, for picking and dragging. */
export function drawMotion(ctx: Ctx, W: number, H: number, g: Graphic, t: number): Box | null {
  const comp = g.comp
  if (!comp || g.off) return null
  const { el, alpha } = clock(g, t)
  const { ox, oy, u, box } = origin(ctx, g, W, H, Math.min(W, H) * (g.size ?? 1))
  ctx.save()
  ctx.globalAlpha *= alpha
  for (const l of comp.layers) {
    const p = progress(l, el)
    if (l.in && el < l.in.at) continue
    const X = (v: number | undefined) => ox + (v ?? 0) * u
    const Y = (v: number | undefined) => oy + (v ?? 0) * u
    if (l.t === 'text') drawText(ctx, l, X(l.x), Y(l.y), u, p)
    else if (l.t === 'line') drawStroke(ctx, [[X(l.x1), Y(l.y1)], [X(l.x2), Y(l.y2)]], l, u, p)
    else if (l.t === 'stroke') drawStroke(ctx, (l.pts ?? []).map(([x, y]) => [X(x), Y(y)] as [number, number]), l, u, p)
    else if (l.t === 'dot') {
      ctx.save()
      const r = (l.r ?? 0.01) * u * (l.in?.move === 'stamp' ? 1 + 0.6 * (1 - out3(p)) : 1)
      ctx.globalAlpha *= clamp01(p * 3)
      ctx.fillStyle = l.ink ?? '#ffffff'
      shade(ctx, u, true)
      ctx.beginPath()
      ctx.arc(X(l.x), Y(l.y), r, 0, Math.PI * 2)
      ctx.fill()
      ctx.restore()
    } else if (l.t === 'rect') drawRect(ctx, l, X(l.x), Y(l.y), u, p)
    else if (l.t === 'photo') drawPhoto(ctx, l, X(l.x), Y(l.y), u, p)
  }
  ctx.restore()
  const pad = 0.015 * u
  return { id: g.id, x: ox + box[0] * u - pad, y: oy + box[1] * u - pad, w: (box[2] - box[0]) * u + 2 * pad, h: (box[3] - box[1]) * u + 2 * pad }
}

/** Identical keys draw identical pixels: a design changes every frame while
 *  it arrives and leaves, and holds still in between. */
export function motionKey(g: Graphic, t: number, fps = 30): string {
  const comp = g.comp
  if (!comp || g.off) return ''
  const d = Math.max(0.01, g.shown_end - g.start)
  const el = t - g.start
  const intro = settledAt(comp)
  const k = intro > 0 ? Math.min(1, (d * 0.7) / intro) : 1
  const o = Math.min(comp.out ?? 0.5, d * 0.25)
  if (el / k >= intro && el <= d - o) return `${g.id}:held:${g.size ?? 1}`
  return `${g.id}:${Math.round(el * fps)}`
}

/** A design as a gallery tile shows it: its sample composition, as long as it lasts. */
export function sampleMotion(id: string, comp: MotionComp, dur: number): Graphic {
  return { id: `tile-${id}`, piece: 'motion', design: id, comp, text: '', sub: '', tint: '#ffffff', dur,
    anchor: { to: 'edit' }, at: 0, start: 0, end: dur, shown_end: dur, place: null }
}
