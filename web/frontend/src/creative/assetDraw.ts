// Creative assets, drawn (the brief of 2026-12-14: "a reusable library of
// creator-quality visual editing assets that our AI director can select and
// apply"). Five collections, each one visual identity; ten assets to begin
// with. What each is for, its parameters and where it must not be used live
// in registry.json beside this file (read by web/backend/creative.py for
// whoever selects); this file is only how they look and move.
//
// The same contract as graphicDraw.ts and overlayDraw.ts, on purpose, so
// these can ride the editor's existing preview and export without a new
// renderer: every asset is a pure function of (frame size, seconds into it,
// its length, its parameters). Nothing accumulates and nothing reads the
// clock, so any frame can be drawn in any order and the preview and the
// export draw the same pixels. Sizes come from the frame's short side `u`,
// positions from the caption safe area. Everything is drawn over the
// creator's own frames in code: no image files, nothing generated, and only
// the openly licensed faces already in public/fonts.
//
// Every size, colour and timing here is a prior, set by eye in the gallery
// (creative-gallery.html).

import { safe } from '../overlayDraw.ts'

type Ctx = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D
export type Pt = { x: number; y: number }
export type ParamValue = string | number | boolean | Pt | null | undefined
export type AssetParams = Record<string, ParamValue>
export type AssetId =
  | 'nyc.masthead' | 'nyc.location'
  | 'kr.subtitle' | 'kr.note'
  | 'diary.timestamp' | 'diary.viewfinder'
  | 'film.border' | 'film.freeze'
  | 'genz.arrow' | 'genz.scribble'

// ---- the five identities -----------------------------------------------------
// One palette, one pair of faces and one way of moving per collection. An
// asset takes its colours from here and nowhere else; `ink` may be swapped
// for another colour of the same collection (param "colour"), never for a
// free one, which is what keeps a video in one voice.

const PLAYFAIR = '"VC Playfair Display", "Playfair Display", Georgia, serif'
const MONTSERRAT = '"VC Montserrat", "Montserrat", "Helvetica Neue", sans-serif'
const INTER = '"VC Inter", "Inter", "Apple SD Gothic Neo", "Noto Sans KR", "Helvetica Neue", sans-serif'
const CORMORANT = '"VC Cormorant Garamond", "Cormorant Garamond", Georgia, serif'
const JETBRAINS = '"VC JetBrains Mono", "JetBrains Mono", Menlo, monospace'
const CAVEAT = '"VC Caveat", "Caveat", "Bradley Hand", cursive'
const REENIE = '"VC Reenie Beanie", "Reenie Beanie", "Bradley Hand", cursive'

export const COLLECTIONS = {
  nyc: { colours: { paper: '#f4f1ea', ink: '#141414', signal: '#d43d2a' } },
  kr: { colours: { milk: '#f7f3ec', oat: '#d9cfc0', sage: '#aab8a2' } },
  diary: { colours: { amber: '#ffb347', white: '#f5f5f0', rec: '#ff3b30' } },
  film: { colours: { cream: '#f1e4b0', bone: '#ece6d8', black: '#0b0a09', edge: '#e8a13a' } },
  genz: { colours: { marker: '#fbfaf5', pink: '#ff5fa2', lime: '#cdf564', cobalt: '#3d5cff' } },
} as const
type CollectionId = keyof typeof COLLECTIONS

/** What is drawn when a parameter is left out. registry.json carries the same
 *  values for whoever selects; creativeAssets.test.ts holds the two together. */
export const DEFAULTS: Record<AssetId, AssetParams> = {
  'nyc.masthead': { kicker: 'Vol. 12 · December', title: 'A Sunday in the city', colour: 'paper' },
  'nyc.location': { number: '03', place: 'West Village', line: 'eight forty in the morning', colour: 'paper' },
  'kr.subtitle': { text: 'slow morning, nowhere to be', sub: '', colour: 'milk' },
  'kr.note': { text: 'oat latte', sub: 'the usual', point: { x: 0.5, y: 0.55 }, colour: 'milk' },
  'diary.timestamp': { date: "'26 12 14", time: '', corner: 'bottom-right', colour: 'amber' },
  'diary.viewfinder': { point: null, label: '', battery: true, colour: 'white' },
  'film.border': { stock: 'VIBE 400', frame: '12', weave: false },
  'film.freeze': { text: 'this is june.', sub: 'said ten minutes. meant forty.', colour: 'cream' },
  'genz.arrow': { text: 'this one!!', point: { x: 0.55, y: 0.5 }, colour: 'marker' },
  'genz.scribble': { kind: 'circle', text: '', point: { x: 0.5, y: 0.5 }, width: 0.4, colour: 'pink' },
}

/** How long an asset is on when nobody says (seconds). */
export const LIFE: Record<AssetId, number> = {
  'nyc.masthead': 3.6, 'nyc.location': 3.0, 'kr.subtitle': 3.0, 'kr.note': 3.0, 'diary.timestamp': 4.0,
  'diary.viewfinder': 4.0, 'film.border': 5.0, 'film.freeze': 2.6, 'genz.arrow': 2.4, 'genz.scribble': 2.2,
}
export const ASSET_IDS = Object.keys(DEFAULTS) as AssetId[]
/** What each is called, and its collection, in the editor's words (registry.json says the same; a test holds them together). */
export const NAMES: Record<AssetId, string> = {
  'nyc.masthead': 'Masthead title', 'nyc.location': 'Contents-page location', 'kr.subtitle': 'Soft subtitle', 'kr.note': 'Leader-line note',
  'diary.timestamp': 'Camera date stamp', 'diary.viewfinder': 'Viewfinder', 'film.border': '35 mm border',
  'film.freeze': 'Freeze-frame introduction', 'genz.arrow': 'Marker arrow', 'genz.scribble': 'Marker mark',
}
export const COLLECTION_NAMES: Record<keyof typeof COLLECTIONS, string> = {
  nyc: 'NYC Editorial', kr: 'Korean Minimal', diary: 'Digital Diary', film: 'Indie Film', genz: 'Playful Gen Z',
}
/** Points at something in the picture: dragging it on the preview moves the point. */
export const POINTED: AssetId[] = ['nyc.location', 'kr.note', 'diary.viewfinder', 'genz.arrow', 'genz.scribble']
/** The words of each the creator can retype in the editor: [parameter, what it is called]. */
export const WORDS: Record<AssetId, [string, string][]> = {
  'nyc.masthead': [['title', 'Title'], ['kicker', 'Line above']],
  'nyc.location': [['place', 'Place'], ['number', 'Number'], ['line', 'Line under']],
  'kr.subtitle': [['text', 'Words'], ['sub', 'Second line']],
  'kr.note': [['text', 'Label'], ['sub', 'Aside']],
  'diary.timestamp': [['date', 'Date'], ['time', 'Time']],
  'diary.viewfinder': [['label', 'Label']],
  'film.border': [['stock', 'Edge print'], ['frame', 'Frame number']],
  'film.freeze': [['text', 'Words'], ['sub', 'Line under']],
  'genz.arrow': [['text', 'Words']],
  'genz.scribble': [['text', 'Words']],
}
/** Covers the whole frame: placed nowhere, dragged nowhere. */
export const FRAMEWIDE: AssetId[] = ['diary.viewfinder', 'film.border', 'film.freeze']
const BOIL_FPS = 8          // hand-drawn lines are redrawn this often, as an animator on twos-and-threes would
const WEAVE_FPS = 12

// ---- fonts -------------------------------------------------------------------

const FACES: [string, string, string, string][] = [
  ['VC Playfair Display', '400', 'italic', 'playfair-display/playfair-display-latin-400-italic'],
  ['VC Playfair Display', '700', 'normal', 'playfair-display/playfair-display-latin-700-normal'],
  ['VC Montserrat', '300', 'normal', 'montserrat/montserrat-latin-300-normal'],
  ['VC Montserrat', '500', 'normal', 'montserrat/montserrat-latin-500-normal'],
  ['VC Inter', '300', 'normal', 'inter/inter-latin-300-normal'],
  ['VC Inter', '400', 'normal', 'inter/inter-latin-400-normal'],
  ['VC Cormorant Garamond', '500', 'italic', 'cormorant-garamond/cormorant-garamond-latin-500-italic'],
  ['VC JetBrains Mono', '500', 'normal', 'jetbrains-mono/jetbrains-mono-latin-500-normal'],
  ['VC Caveat', '700', 'normal', 'caveat/caveat-latin-700-normal'],
  ['VC Reenie Beanie', '400', 'normal', 'reenie-beanie/reenie-beanie-latin-400-normal'],
]
let facesAdded = false
/** The bundled faces these assets use, loaded before the first draw. Adding a
 *  face the app's own stylesheet already has is harmless: same name, same file. */
export async function ensureAssetFonts(): Promise<void> {
  if (typeof document === 'undefined' || !document.fonts || typeof FontFace === 'undefined') return
  if (!facesAdded) {
    facesAdded = true
    for (const [family, weight, style, file] of FACES) {
      document.fonts.add(new FontFace(family, `url(/fonts/${file}.woff2) format('woff2')`, { weight, style, display: 'swap' }))
    }
  }
  await Promise.all(FACES.map(([family, weight, style]) => document.fonts.load(`${style} ${weight} 40px "${family}"`).catch(() => [])))
}

// ---- time ----------------------------------------------------------------------

const clamp01 = (x: number) => Math.max(0, Math.min(1, x))
const lerp = (a: number, b: number, x: number) => a + (b - a) * x
/** settles without a bounce: the editorial and film collections */
const out5 = (x: number) => 1 - (1 - clamp01(x)) ** 5
const out3 = (x: number) => 1 - (1 - clamp01(x)) ** 3
const inOut = (x: number) => { x = clamp01(x); return x < 0.5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2 }
/** a small overshoot: only the playful collection is allowed it */
const back = (x: number) => { x = clamp01(x); const c = 1.9; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2 }
const win = (el: number, a: number, d: number) => clamp01((el - a) / Math.max(1e-6, d))

type Life = { el: number; raw: number; dur: number; out: number }
/** An asset's clock. On a short life the entrance is quickened so it never
 *  spends most of its time arriving; `out` runs 0 -> 1 over the leave. */
function lifeOf(el: number, dur: number, intro: number, outro: number): Life {
  const k = Math.min(1, (dur * 0.55) / Math.max(0.01, intro))
  const o = Math.min(outro, dur * 0.2)
  return { el: el / k, raw: el, dur, out: o > 0 ? clamp01(1 - (dur - el) / o) : 0 }
}

function seeded(seed: string) {
  let h = 2166136261
  for (let i = 0; i < seed.length; i++) { h ^= seed.charCodeAt(i); h = Math.imul(h, 16777619) }
  return () => { h ^= h << 13; h ^= h >>> 17; h ^= h << 5; return ((h >>> 0) % 100000) / 100000 }
}

// ---- drawing helpers -------------------------------------------------------------

type F = { ctx: Ctx; W: number; H: number; u: number; s: ReturnType<typeof safe>; el: number; dur: number; p: AssetParams }

function track(ctx: Ctx, px: number) {
  if ('letterSpacing' in ctx) (ctx as { letterSpacing: string }).letterSpacing = `${px.toFixed(2)}px`
}
/** A soft dark edge so thin type reads over any picture. Not a glow: black, low, close. */
function shade(ctx: Ctx, u: number, a = 0.5, blur = 0.022, dy = 0.003) {
  ctx.shadowColor = `rgba(0,0,0,${a})`
  ctx.shadowBlur = blur * u
  ctx.shadowOffsetX = 0
  ctx.shadowOffsetY = dy * u
}
function noShade(ctx: Ctx) {
  ctx.shadowColor = 'rgba(0,0,0,0)'
  ctx.shadowBlur = 0
  ctx.shadowOffsetX = 0
  ctx.shadowOffsetY = 0
}
function rgba(hex: string, a: number) {
  const n = parseInt(hex.slice(1), 16)
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${clamp01(a)})`
}
const str = (v: ParamValue, most = 80) => (typeof v === 'string' ? v : v == null ? '' : String(v)).trim().slice(0, most)
function colourOf(c: CollectionId, p: AssetParams, fallback: string): string {
  const set = COLLECTIONS[c].colours as Record<string, string>
  return set[str(p.colour)] ?? set[fallback]
}
function pointOf(v: ParamValue, W: number, H: number): { x: number; y: number } | null {
  if (!v || typeof v !== 'object') return null
  const x = Number((v as Pt).x), y = Number((v as Pt).y)
  if (!Number.isFinite(x) || !Number.isFinite(y)) return null
  return { x: clamp01(x) * W, y: clamp01(y) * H }
}

/** Words broken into at most `lines` rows inside `maxW`, the type made smaller
 *  (never under 55%) until they fit: a long title shrinks rather than runs off. */
function fit(ctx: Ctx, text: string, font: (px: number) => string, px: number, maxW: number, lines = 2, tr = 0): { rows: string[]; px: number } {
  const words = text.split(/\s+/).filter(Boolean)
  for (let size = px; ; size *= 0.94) {
    ctx.font = font(size)
    track(ctx, tr * size)
    const breakAt = (limit: number) => {
      const out: string[] = []
      let cur = ''
      for (const w of words) {
        const next = cur ? `${cur} ${w}` : w
        if (cur && ctx.measureText(next).width > limit) { out.push(cur); cur = w } else cur = next
      }
      if (cur) out.push(cur)
      return out
    }
    let rows = breakAt(maxW)
    // no last row of one short word: the narrowest measure that keeps the same number of rows
    for (let limit = maxW * 0.95; rows.length > 1 && limit > maxW * 0.4; limit -= maxW * 0.05) {
      const tighter = breakAt(limit)
      if (tighter.length !== rows.length) break
      rows = tighter
    }
    const wide = Math.max(0, ...rows.map((r) => ctx.measureText(r).width))
    if ((rows.length <= lines && wide <= maxW) || size <= px * 0.55) return { rows: rows.slice(0, lines), px: size }
  }
}

/** One row of type rising from behind its own baseline: the mask is the row's
 *  box, so the letters are cut by a straight edge as they come up (and go). */
function maskedRow(ctx: Ctx, text: string, x: number, top: number, h: number, w: number, k: number, align: CanvasTextAlign = 'left') {
  if (k <= 0) return
  ctx.save()
  ctx.beginPath()
  const x0 = align === 'center' ? x - w / 2 : align === 'right' ? x - w : x
  ctx.rect(x0 - h * 0.2, top - h * 0.12, w + h * 0.4, h * 1.24)
  ctx.clip()
  ctx.textAlign = align
  ctx.textBaseline = 'alphabetic'
  ctx.fillText(text, x, top + h * 0.8 + (1 - k) * h * 1.15)
  ctx.restore()
}

/** A line as a hand draws it: through the given points, each nudged a little,
 *  sampled along a smooth curve. `rnd` decides the nudges, so the same seed is
 *  the same line and a new seed is the same line drawn again (the boil). */
function hand(pts: [number, number][], rnd: () => number, wob: number, per = 10): [number, number][] {
  const q = pts.map(([x, y], i) => (i === 0 || i === pts.length - 1 ? [x + (rnd() - 0.5) * wob * 0.6, y + (rnd() - 0.5) * wob * 0.6] : [x + (rnd() - 0.5) * wob * 2, y + (rnd() - 0.5) * wob * 2]) as [number, number])
  const out: [number, number][] = []
  const at = (i: number) => q[Math.max(0, Math.min(q.length - 1, i))]
  for (let i = 0; i < q.length - 1; i++) {
    const [p0, p1, p2, p3] = [at(i - 1), at(i), at(i + 1), at(i + 2)]
    for (let j = 0; j < per; j++) {
      const t = j / per, t2 = t * t, t3 = t2 * t
      out.push([
        0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
        0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3),
      ])
    }
  }
  out.push(q[q.length - 1])
  return out
}

/** The first `k` of a hand line, in a pen whose weight swells in the middle
 *  and thins at both ends, as a felt tip does when it lands and lifts. */
function penStroke(ctx: Ctx, pts: [number, number][], k: number, w: number, colour: string) {
  if (k <= 0 || pts.length < 2) return
  const len: number[] = [0]
  for (let i = 1; i < pts.length; i++) len.push(len[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
  const total = len[len.length - 1], upto = total * clamp01(k)
  ctx.strokeStyle = colour
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  for (let i = 1; i < pts.length; i++) {
    if (len[i - 1] >= upto) break
    const a = pts[i - 1]
    let b = pts[i]
    if (len[i] > upto) { const f = (upto - len[i - 1]) / Math.max(1e-6, len[i] - len[i - 1]); b = [lerp(a[0], b[0], f), lerp(a[1], b[1], f)] }
    const m = (len[i - 1] + len[i]) / 2 / Math.max(1e-6, total)
    ctx.lineWidth = w * (0.55 + 0.45 * Math.sin(Math.PI * clamp01(m)) ** 0.6)
    ctx.beginPath()
    ctx.moveTo(a[0], a[1])
    ctx.lineTo(b[0], b[1])
    ctx.stroke()
  }
}

/** The seed of a hand line at this moment: one drawing while it is being
 *  drawn on, then redrawn BOIL_FPS times a second so it stays alive. */
const boil = (id: string, el: number, on: boolean) => `${id}:${on ? Math.floor(el * BOIL_FPS) % 3 : 0}`

// ---- 1. NYC Editorial ---------------------------------------------------------------
// A magazine, not a title card: a small tracked kicker, a hairline, a large
// italic serif. Left-aligned on one edge, everything on the same grid, one
// red square as the only colour. Type comes up from behind its baseline.

function nycMasthead(f: F) {
  const { ctx, W, H, u, s, p } = f
  const L = lifeOf(f.el, f.dur, 1.3, 0.45)
  const ink = colourOf('nyc', p, 'paper')
  const x = s.l, maxW = W - s.l - s.r
  const kicker = str(p.kicker, 48).toUpperCase(), title = str(p.title, 64)
  const kpx = 0.023 * u
  const t = fit(ctx, title, (px) => `italic 400 ${px}px ${PLAYFAIR}`, 0.118 * u, maxW, 3, -0.012)
  const rowH = t.px * 1.04
  const blockH = kpx * 3.1 + rowH * t.rows.length
  const top = H - s.b - blockH
  const gone = out3(L.out)
  ctx.globalAlpha = 1 - gone

  // the red square and the kicker
  const k0 = out5(win(L.el, 0, 0.5))
  ctx.fillStyle = COLLECTIONS.nyc.colours.signal
  noShade(ctx)
  ctx.fillRect(x, top + kpx * 0.12, kpx * 0.72 * k0, kpx * 0.72)
  shade(ctx, u, 0.55, 0.018)
  ctx.fillStyle = ink
  ctx.font = `500 ${kpx}px ${MONTSERRAT}`
  track(ctx, kpx * 0.24)
  maskedRow(ctx, kicker, x + kpx * 1.5, top - kpx * 0.06, kpx * 1.15, ctx.measureText(kicker).width, out5(win(L.el, 0.08, 0.55)))

  // the hairline draws from the left margin across the measure
  const ruleY = top + kpx * 2.05
  const rk = inOut(win(L.el, 0.15, 0.75))
  noShade(ctx)
  ctx.fillStyle = rgba(ink, 0.9)
  ctx.fillRect(x, ruleY, maxW * rk, Math.max(1, u * 0.0016))

  // the title, a row at a time
  shade(ctx, u, 0.5, 0.03)
  ctx.fillStyle = ink
  ctx.font = `italic 400 ${t.px}px ${PLAYFAIR}`
  track(ctx, -0.012 * t.px)
  t.rows.forEach((row, i) => {
    const k = out5(win(L.el, 0.32 + i * 0.11, 0.8))
    maskedRow(ctx, row, x, top + kpx * 3.1 + i * rowH, rowH, ctx.measureText(row).width, k)
  })
}

// A place or a chapter, set like a contents page: a numeral, an upright
// hairline, the place in tracked capitals over a small italic line. The two
// sides slide out from behind the hairline.
function nycLocation(f: F) {
  const { ctx, W, H, u, s, p } = f
  const L = lifeOf(f.el, f.dur, 1.2, 0.4)
  const ink = colourOf('nyc', p, 'paper')
  const number = str(p.number, 3), place = str(p.place, 28).toUpperCase(), line = str(p.line, 44)
  const at = pointOf(p.point, W, H)
  const cy = at ? at.y : H * 0.66
  const npx = 0.135 * u, gap = 0.034 * u
  const ruleH = 0.15 * u
  ctx.font = `italic 400 ${npx}px ${PLAYFAIR}`
  track(ctx, 0)
  const nW = number ? ctx.measureText(number).width : 0
  const right = W - s.r - (s.l + nW + gap * 2)
  const pl = fit(ctx, place, (px) => `500 ${px}px ${MONTSERRAT}`, 0.035 * u, right, 1, 0.3)
  const plW = ctx.measureText(pl.rows[0] ?? '').width
  ctx.font = `italic 400 ${0.032 * u}px ${PLAYFAIR}`
  track(ctx, 0)
  const lnW = ctx.measureText(line).width
  const total = nW + gap * 2 + Math.max(plW, lnW)
  const x0 = at ? Math.max(s.l, Math.min(W - s.r - total, at.x - nW - gap)) : s.l
  const ruleX = x0 + nW + gap
  ctx.globalAlpha = 1 - out3(L.out)

  // the hairline grows from its middle
  const rk = out5(win(L.el, 0, 0.55))
  shade(ctx, u, 0.4, 0.012)
  ctx.fillStyle = COLLECTIONS.nyc.colours.signal
  ctx.fillRect(ruleX - Math.max(1, u * 0.0016), cy - (ruleH / 2) * rk, Math.max(2, u * 0.0032), ruleH * rk)

  // the numeral comes out to the left of it, the words to the right
  const side = (k: number, left: boolean, draw: (dx: number) => void) => {
    if (k <= 0) return
    ctx.save()
    ctx.beginPath()
    if (left) ctx.rect(0, cy - ruleH, ruleX - gap * 0.35, ruleH * 2)
    else ctx.rect(ruleX + gap * 0.35, cy - ruleH, W, ruleH * 2)
    ctx.clip()
    draw((1 - k) * (left ? 1 : -1) * 0.09 * u)
    ctx.restore()
  }
  shade(ctx, u, 0.5, 0.026)
  ctx.fillStyle = ink
  ctx.textBaseline = 'middle'
  side(out5(win(L.el, 0.22, 0.7)), true, (dx) => {
    ctx.font = `italic 400 ${npx}px ${PLAYFAIR}`
    track(ctx, 0)
    ctx.textAlign = 'right'
    ctx.fillText(number, ruleX - gap + dx, cy + npx * 0.02)
  })
  side(out5(win(L.el, 0.3, 0.7)), false, (dx) => {
    ctx.textAlign = 'left'
    ctx.font = `500 ${pl.px}px ${MONTSERRAT}`
    track(ctx, 0.3 * pl.px)
    ctx.fillText(pl.rows[0] ?? '', ruleX + gap + dx, cy - 0.025 * u)
  })
  side(out5(win(L.el, 0.42, 0.7)), false, (dx) => {
    ctx.textAlign = 'left'
    ctx.font = `italic 400 ${0.032 * u}px ${PLAYFAIR}`
    track(ctx, 0)
    ctx.globalAlpha *= 0.92
    ctx.fillText(line, ruleX + gap + dx, cy + 0.028 * u)
  })
}

// ---- 2. Korean Minimal ----------------------------------------------------------------
// Almost nothing: small light lowercase with air between the letters, low and
// centred, a second quieter line under it. Letters arrive one after another,
// each a short fade and a few pixels of rise; nothing ever moves fast.

function krSubtitle(f: F) {
  const { ctx, W, H, u, s, p } = f
  const L = lifeOf(f.el, f.dur, 1.4, 0.6)
  const ink = colourOf('kr', p, 'milk')
  const text = str(p.text, 64).toLowerCase(), sub = str(p.sub, 64)
  const maxW = W - s.l - s.r
  const a = fit(ctx, text, (px) => `300 ${px}px ${INTER}`, 0.038 * u, maxW, 2, 0.045)
  const rowH = a.px * 1.5
  const spx = a.px * 0.7
  const blockH = rowH * a.rows.length + (sub ? spx * 1.9 : 0)
  const top = H - s.b - blockH
  const fade = 1 - inOut(L.out)
  shade(ctx, u, 0.55, 0.02, 0.002)
  ctx.fillStyle = ink
  ctx.textBaseline = 'alphabetic'
  ctx.textAlign = 'left'
  const step = Math.min(0.03, 0.9 / Math.max(1, text.length))
  let n = 0
  a.rows.forEach((row, i) => {
    ctx.font = `300 ${a.px}px ${INTER}`
    const tr = 0.045 * a.px
    track(ctx, 0)
    const chars = [...row]
    const widths = chars.map((c) => ctx.measureText(c).width + tr)
    let x = W / 2 - (widths.reduce((q, w) => q + w, 0) - tr) / 2
    const y = top + i * rowH + a.px
    chars.forEach((c, j) => {
      const k = out3(win(L.el, n * step, 0.5))
      n++
      if (k > 0 && c.trim()) {
        ctx.globalAlpha = k * fade
        ctx.fillText(c, x, y + (1 - k) * 0.008 * u)
      }
      x += widths[j]
    })
  })
  if (sub) {
    const k = inOut(win(L.el, 0.35 + n * step * 0.6, 0.8))
    ctx.globalAlpha = 0.72 * k * fade
    ctx.font = `300 ${spx}px ${INTER}`
    track(ctx, 0.06 * spx)
    ctx.textAlign = 'center'
    ctx.fillText(sub, W / 2, top + rowH * a.rows.length + spx * 1.25)
  }
}

// A quiet label on a thing in the picture: a dot on it, a thin line away from
// it, two small lines of type at the line's end. The label goes to whichever
// side of the subject has more room, so it never covers what it names.
function krNote(f: F) {
  const { ctx, W, H, u, s, p } = f
  const L = lifeOf(f.el, f.dur, 1.3, 0.5)
  const ink = colourOf('kr', p, 'milk')
  const at = pointOf(p.point, W, H) ?? { x: W / 2, y: H * 0.55 }
  const text = str(p.text, 32).toLowerCase(), sub = str(p.sub, 40).toLowerCase()
  const tpx = 0.034 * u, spx = 0.024 * u
  ctx.font = `400 ${tpx}px ${INTER}`
  track(ctx, 0.05 * tpx)
  const tW = ctx.measureText(text).width
  ctx.font = `300 ${spx}px ${INTER}`
  track(ctx, 0.07 * spx)
  const sW = ctx.measureText(sub).width
  const labelW = Math.max(tW, sW, 0.08 * u)
  const right = at.x < W / 2 ? true : false                       // the label goes toward the middle of the frame
  const up = at.y > H * 0.35
  const rise = 0.17 * u, run = 0.03 * u
  const kx = at.x + (right ? 1 : -1) * rise * 0.62, ky = at.y + (up ? -1 : 1) * rise
  let ex = kx + (right ? 1 : -1) * (run + labelW)
  ex = Math.max(s.l, Math.min(W - s.r, ex))
  const fade = 1 - inOut(L.out)
  ctx.globalAlpha = fade

  // the dot, with one ring that opens and fades
  shade(ctx, u, 0.45, 0.012, 0.0015)
  const dk = out3(win(L.el, 0, 0.35))
  ctx.fillStyle = ink
  ctx.beginPath()
  ctx.arc(at.x, at.y, 0.0052 * u * dk, 0, Math.PI * 2)
  ctx.fill()
  const ring = win(L.el, 0.05, 0.9)
  if (ring > 0 && ring < 1) {
    ctx.strokeStyle = rgba(ink, (1 - ring) * 0.7)
    ctx.lineWidth = Math.max(1, 0.0014 * u)
    ctx.beginPath()
    ctx.arc(at.x, at.y, lerp(0.006, 0.026, out3(ring)) * u, 0, Math.PI * 2)
    ctx.stroke()
  }

  // the leader: out on the diagonal, then level
  const lk = inOut(win(L.el, 0.2, 0.7))
  const d1 = Math.hypot(kx - at.x, ky - at.y), d2 = Math.abs(ex - kx), go = (d1 + d2) * lk
  ctx.strokeStyle = rgba(ink, 0.95)
  ctx.lineWidth = Math.max(1, 0.002 * u)
  ctx.lineCap = 'round'
  ctx.beginPath()
  const gap = 0.012 * u / Math.max(1e-6, d1)
  ctx.moveTo(lerp(at.x, kx, gap), lerp(at.y, ky, gap))
  const a1 = Math.min(1, go / d1)
  ctx.lineTo(lerp(at.x, kx, Math.max(gap, a1)), lerp(at.y, ky, Math.max(gap, a1)))
  if (go > d1) ctx.lineTo(kx + (ex - kx) * ((go - d1) / Math.max(1e-6, d2)), ky)
  ctx.stroke()

  // the words sit on the level part, at its far end
  const tk = out3(win(L.el, 0.6, 0.6)), sk = out3(win(L.el, 0.78, 0.6))
  shade(ctx, u, 0.55, 0.02, 0.002)
  ctx.fillStyle = ink
  ctx.textAlign = right ? 'right' : 'left'
  ctx.textBaseline = 'alphabetic'
  ctx.globalAlpha = tk * fade
  ctx.font = `400 ${tpx}px ${INTER}`
  track(ctx, 0.05 * tpx)
  ctx.fillText(text, ex, ky - 0.014 * u + (1 - tk) * 0.006 * u)
  if (sub) {
    ctx.globalAlpha = 0.88 * sk * fade
    ctx.font = `300 ${spx}px ${INTER}`
    track(ctx, 0.07 * spx)
    ctx.fillText(sub, ex, ky + spx * 1.35)
  }
}

// ---- 3. Digital Diary ---------------------------------------------------------------------
// The back of a 2000s compact camera. Light-up segments and a monospace
// readout; things switch on, they do not ease. The date is drawn segment by
// segment in code, so it is a real seven-segment display and no font.

const SEG: Record<string, string> = {
  '0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgecd', '7': 'abc', '8': 'abcdefg',
  '9': 'abfgcd', '-': 'g',
}
/** One character of a seven-segment display in a w x h cell; returns its advance. */
function sevenSeg(ctx: Ctx, ch: string, x: number, y: number, h: number): number {
  const w = h * 0.5, t = h * 0.135, g = t * 0.2
  if (ch === ' ') return w * 0.62
  if (ch === "'") { ctx.fillRect(x + w * 0.18, y, t * 0.9, h * 0.2); return w * 0.5 }
  if (ch === ':' || ch === '.') {
    const r = t * 0.52
    if (ch === ':') ctx.fillRect(x + w * 0.2 - r, y + h * 0.3 - r, r * 2, r * 2)
    ctx.fillRect(x + w * 0.2 - r, y + (ch === ':' ? h * 0.7 : h) - r, r * 2, r * 2)
    return w * 0.55
  }
  const on = SEG[ch]
  if (!on) return w * 0.62
  const bar = (x0: number, y0: number, len: number, horiz: boolean) => {
    ctx.beginPath()
    if (horiz) {
      ctx.moveTo(x0 + g, y0); ctx.lineTo(x0 + g + t / 2, y0 - t / 2); ctx.lineTo(x0 + len - g - t / 2, y0 - t / 2)
      ctx.lineTo(x0 + len - g, y0); ctx.lineTo(x0 + len - g - t / 2, y0 + t / 2); ctx.lineTo(x0 + g + t / 2, y0 + t / 2)
    } else {
      ctx.moveTo(x0, y0 + g); ctx.lineTo(x0 + t / 2, y0 + g + t / 2); ctx.lineTo(x0 + t / 2, y0 + len - g - t / 2)
      ctx.lineTo(x0, y0 + len - g); ctx.lineTo(x0 - t / 2, y0 + len - g - t / 2); ctx.lineTo(x0 - t / 2, y0 + g + t / 2)
    }
    ctx.closePath()
    ctx.fill()
  }
  const l = x + t / 2, r = x + w - t / 2, top = y + t / 2, mid = y + h / 2, bot = y + h - t / 2
  if (on.includes('a')) bar(l, top, r - l, true)
  if (on.includes('g')) bar(l, mid, r - l, true)
  if (on.includes('d')) bar(l, bot, r - l, true)
  if (on.includes('f')) bar(l, top, mid - top, false)
  if (on.includes('b')) bar(r, top, mid - top, false)
  if (on.includes('e')) bar(l, mid, bot - mid, false)
  if (on.includes('c')) bar(r, mid, bot - mid, false)
  return w + h * 0.16
}
function sevenWidth(text: string, h: number): number {
  let x = 0
  for (const ch of text) x += ch === ' ' ? h * 0.31 : ch === "'" ? h * 0.25 : ch === ':' || ch === '.' ? h * 0.275 : h * 0.66
  return x - (text ? h * 0.16 : 0)
}

function diaryTimestamp(f: F) {
  const { ctx, W, H, u, s, p } = f
  const ink = colourOf('diary', p, 'amber')
  const text = [str(p.date, 12), str(p.time, 8)].filter(Boolean).join('  ').replace(/[^0-9 :'.-]/g, '')
  if (!text) return
  const h = 0.058 * u
  const w = sevenWidth(text, h)
  const corner = str(p.corner) || 'bottom-right'
  const pad = 0.012 * u
  const x = corner.endsWith('left') ? s.l * 0.8 + pad : W - s.r * 0.75 - w - pad
  const y = corner.startsWith('top') ? s.t * 0.7 + pad : H - s.b * 0.62 - h - pad
  // it switches on: two frames of half light, then steady. No ease, no fade.
  const el = f.el
  const a = el < 0.06 ? 0.35 : el < 0.12 ? 0 : el < 0.2 ? 0.7 : f.dur - el < 0.07 ? 0.3 : 1
  if (a <= 0) return
  ctx.save()
  ctx.transform(1, 0, -0.1, 1, (y + h) * 0.1, 0)             // the lean of a camera's date stamp
  // the stamp bleeds a little into the picture, as it did on the print
  ctx.shadowColor = rgba(ink, 0.55 * a)
  ctx.shadowBlur = 0.012 * u
  ctx.shadowOffsetX = 0
  ctx.shadowOffsetY = 0
  ctx.fillStyle = rgba(ink, 0.95 * a)
  let cx = x
  for (const ch of text) cx += sevenSeg(ctx, ch, cx, y, h)
  ctx.restore()
}

const two = (n: number) => String(Math.floor(n)).padStart(2, '0')

// The camera's own display over the picture: corner marks, a REC light, a
// running counter, a battery, and a focus frame that finds the subject and
// locks. The counter counts this shot's own seconds; nothing on it is made up.
function diaryViewfinder(f: F) {
  const { ctx, W, H, u, s, p } = f
  const ink = colourOf('diary', p, 'white')
  const el = f.el
  const on = el < 0.05 ? 0 : el < 0.1 ? 0.5 : f.dur - el < 0.06 ? 0.4 : 1       // switches on, switches off
  if (on <= 0) return
  ctx.globalAlpha = on
  const m = { l: Math.max(s.l * 0.6, 0.04 * u), r: Math.max(s.l * 0.6, 0.04 * u), t: Math.max(s.t * 0.55, 0.045 * u), b: Math.max(s.t * 0.55, 0.045 * u) }
  const lw = Math.max(1.5, 0.0028 * u)
  shade(ctx, u, 0.5, 0.008, 0.001)
  ctx.strokeStyle = ink
  ctx.fillStyle = ink
  ctx.lineWidth = lw
  ctx.lineCap = 'square'
  // corner marks
  const arm = 0.05 * u
  for (const [cx, cy, dx, dy] of [[m.l, m.t, 1, 1], [W - m.r, m.t, -1, 1], [m.l, H - m.b, 1, -1], [W - m.r, H - m.b, -1, -1]] as const) {
    ctx.beginPath()
    ctx.moveTo(cx + dx * arm, cy)
    ctx.lineTo(cx, cy)
    ctx.lineTo(cx, cy + dy * arm)
    ctx.stroke()
  }
  // REC and the counter, top left, inside the corner
  const px = 0.027 * u
  const tx = m.l + 0.03 * u, ty = m.t + 0.045 * u
  if (el % 1 < 0.6) {
    ctx.fillStyle = COLLECTIONS.diary.colours.rec
    ctx.beginPath()
    ctx.arc(tx + px * 0.32, ty - px * 0.34, px * 0.3, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.fillStyle = ink
  ctx.font = `500 ${px}px ${JETBRAINS}`
  track(ctx, px * 0.06)
  ctx.textAlign = 'left'
  ctx.textBaseline = 'alphabetic'
  ctx.fillText('REC', tx + px * 0.95, ty)
  const fr = Math.floor((el % 1) * 30)
  ctx.fillText(`${two(el / 3600)}:${two((el / 60) % 60)}:${two(el % 60)}:${two(fr)}`, tx, ty + px * 1.5)
  // battery, top right
  if (p.battery !== false) {
    const bw = px * 1.7, bh = px * 0.78, bx = W - m.r - 0.03 * u - bw, by = ty - bh
    ctx.strokeRect(bx, by, bw, bh)
    ctx.fillRect(bx + bw + lw * 0.5, by + bh * 0.28, lw * 1.2, bh * 0.44)
    for (let i = 0; i < 3; i++) ctx.fillRect(bx + lw * 1.4 + i * ((bw - lw * 2.8) / 3 + 0), by + lw * 1.4, (bw - lw * 2.8) / 3 - lw * 0.8, bh - lw * 2.8)
  }
  // an optional word, bottom left (a mode, a place): the creator's own
  const label = str(p.label, 20).toUpperCase()
  if (label) ctx.fillText(label, tx, H - m.b - 0.03 * u)
  // the focus frame hunts once, then locks on the subject
  const at = pointOf(p.point, W, H)
  if (at) {
    const k = el < 0.25 ? 0 : el < 0.55 ? 0.5 : el < 0.8 ? 0.8 : 1          // three steps, as autofocus hunts
    const size = lerp(0.22, 0.11, k) * u, a2 = size * 0.3
    ctx.strokeStyle = k >= 1 ? ink : rgba(ink, 0.75)
    for (const [dx, dy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]] as const) {
      const cx = at.x + (dx * size) / 2, cy = at.y + (dy * size) / 2
      ctx.beginPath()
      ctx.moveTo(cx - dx * a2, cy)
      ctx.lineTo(cx, cy)
      ctx.lineTo(cx, cy - dy * a2)
      ctx.stroke()
    }
    if (k >= 1 && (el - 0.8) % 1.6 < 1.2) {
      ctx.font = `500 ${px * 0.72}px ${JETBRAINS}`
      ctx.textAlign = 'center'
      ctx.fillText('AF', at.x, at.y + size / 2 + px * 1.1)
    }
  }
}

// ---- 4. Indie Film -----------------------------------------------------------------------------
// A scan of 35 mm: the black of the gate, the stock's name and frame numbers
// printed along the edge in the amber of real edge print, perforations down
// the sides. Slow, a little imperfect, never clean.

function filmBorder(f: F) {
  const { ctx, W, H, u, p } = f
  const C = COLLECTIONS.film.colours
  const tall = H >= W
  // gate weave: the whole border sits a hair differently a few times a second
  const rnd = seeded(`weave:${p.weave ? Math.floor(f.el * WEAVE_FPS) : 0}`)
  const wx = p.weave ? (rnd() - 0.5) * 0.003 * u : 0, wy = p.weave ? (rnd() - 0.5) * 0.003 * u : 0
  const strip = 0.062 * u, thin = 0.014 * u            // the perforated sides, and the other two
  const k = inOut(win(f.el, 0, 0.25)) * (1 - inOut(win(f.el, f.dur - 0.25, 0.25)))
  ctx.globalAlpha = k
  ctx.save()
  ctx.translate(wx, wy)
  // the frame: black everywhere except a window with barely rounded corners
  const x0 = tall ? strip : thin, y0 = tall ? thin : strip
  const w = W - 2 * x0, h = H - 2 * y0, r = 0.012 * u
  ctx.fillStyle = C.black
  ctx.beginPath()
  ctx.rect(-u * 0.02, -u * 0.02, W + u * 0.04, H + u * 0.04)
  ctx.moveTo(x0 + r, y0)
  ctx.arcTo(x0, y0, x0, y0 + r, r); ctx.lineTo(x0, y0 + h - r)
  ctx.arcTo(x0, y0 + h, x0 + r, y0 + h, r); ctx.lineTo(x0 + w - r, y0 + h)
  ctx.arcTo(x0 + w, y0 + h, x0 + w, y0 + h - r, r); ctx.lineTo(x0 + w, y0 + r)
  ctx.arcTo(x0 + w, y0, x0 + w - r, y0, r); ctx.closePath()
  ctx.fill('evenodd')
  // perforations along both long strips: light through the film base
  const hw = 0.021 * u, hh = 0.03 * u, pitch = 0.0475 * u * 1.55
  ctx.fillStyle = rgba(C.bone, 0.9)
  const long = tall ? H : W
  const n = Math.ceil(long / pitch) + 1
  for (let i = 0; i < n; i++) {
    const c = i * pitch + pitch * 0.35
    for (const side of [0, 1]) {
      const across = side === 0 ? strip * 0.36 : (tall ? W : H) - strip * 0.36
      ctx.beginPath()
      if (tall) ctx.roundRect(across - hw / 2, c - hh / 2, hw, hh, hw * 0.22)
      else ctx.roundRect(c - hh / 2, across - hw / 2, hh, hw, hw * 0.22)
      ctx.fill()
    }
  }
  // edge print between the perforations and the picture, reading along the strip
  const stock = str(p.stock, 14).toUpperCase(), num = str(p.frame, 3)
  const epx = 0.0175 * u
  ctx.fillStyle = rgba(C.edge, 0.92)
  ctx.font = `500 ${epx}px ${JETBRAINS}`
  track(ctx, epx * 0.12)
  ctx.textBaseline = 'middle'
  ctx.textAlign = 'left'
  const marks: [number, string][] = [[0.07, stock], [0.36, `▸ ${num}`], [0.62, stock], [0.9, `▸ ${num}A`]]
  for (const [where, word] of marks) {
    if (!word.trim() || word === '▸ ' || word === '▸ A') continue
    ctx.save()
    if (tall) { ctx.translate(strip * 0.8, where * H); ctx.rotate(Math.PI / 2) } else ctx.translate(where * W, strip * 0.8)
    ctx.fillText(word, 0, 0)
    ctx.restore()
    ctx.save()
    if (tall) { ctx.translate(W - strip * 0.8, (1 - where) * H); ctx.rotate(-Math.PI / 2) } else ctx.translate((1 - where) * W - ctx.measureText(word).width, H - strip * 0.8)
    ctx.fillText(word, 0, 0)
    ctx.restore()
  }
  ctx.restore()
}

// The freeze frame of a character's introduction: a frame of white as the
// shutter fires, the picture held a little darker, a name in italic serif
// with a pencil line under it and a dry aside in small capitals. Meant for a
// held frame (the board's freeze_frame); over moving footage it is only a title.
function filmFreeze(f: F) {
  const { ctx, W, H, u, s, p } = f
  const L = lifeOf(f.el, f.dur, 1.2, 0.35)
  const ink = colourOf('film', p, 'cream')
  const text = str(p.text, 40), sub = str(p.sub, 56).toUpperCase()
  const gone = inOut(L.out)
  // the shutter: white for a frame and a half, gone by a fifth of a second
  const flash = f.el < 0.05 ? 0.85 : 1 - out3(win(f.el, 0.05, 0.18))
  noShade(ctx)
  ctx.fillStyle = rgba('#000000', 0.26 * out3(win(f.el, 0.05, 0.4)) * (1 - gone))
  ctx.fillRect(0, 0, W, H)
  if (flash > 0.01) { ctx.fillStyle = rgba('#fffaf0', flash * 0.9); ctx.fillRect(0, 0, W, H) }
  const maxW = W - s.l - s.r
  const t = fit(ctx, text, (px) => `italic 500 ${px}px ${CORMORANT}`, 0.105 * u, maxW, 2, 0)
  const rowH = t.px * 0.98
  const spx = 0.02 * u
  const top = H - s.b - rowH * t.rows.length - spx * 3.4
  ctx.globalAlpha = 1 - gone
  shade(ctx, u, 0.55, 0.03)
  ctx.fillStyle = ink
  ctx.font = `italic 500 ${t.px}px ${CORMORANT}`
  track(ctx, 0)
  let lastW = 0
  t.rows.forEach((row, i) => {
    const k = out5(win(L.el, 0.18 + i * 0.12, 0.7))
    lastW = ctx.measureText(row).width
    ctx.globalAlpha = k * (1 - gone)
    ctx.textAlign = 'left'
    ctx.textBaseline = 'alphabetic'
    ctx.fillText(row, s.l, top + i * rowH + t.px * 0.8 + (1 - k) * 0.012 * u)
  })
  // the pencil line under the last row, drawn left to right, drawn once
  const uy = top + rowH * (t.rows.length - 1) + t.px * 0.98
  const pts = hand([[s.l - 0.004 * u, uy + 0.004 * u], [s.l + lastW * 0.3, uy - 0.003 * u], [s.l + lastW * 0.68, uy + 0.004 * u], [s.l + lastW * 1.02, uy - 0.002 * u]], seeded(`freeze:${text}`), 0.004 * u)
  ctx.globalAlpha = 1 - gone
  penStroke(ctx, pts, inOut(win(L.el, 0.55, 0.5)), 0.0052 * u, ink)
  if (sub) {
    const k = out3(win(L.el, 0.8, 0.6))
    ctx.globalAlpha = 0.86 * k * (1 - gone)
    ctx.font = `300 ${spx}px ${MONTSERRAT}`
    track(ctx, spx * 0.26)
    ctx.textAlign = 'left'
    ctx.fillText(sub, s.l, uy + spx * 2.3)
  }
}

// ---- 5. Playful Gen Z -----------------------------------------------------------------------------
// A marker on the screen. Lines are drawn on, then keep being redrawn a few
// times a second so they wobble like hand animation; words are handwriting,
// tilted, and land with a small overshoot. One colour at a time.

function genzArrow(f: F) {
  const { ctx, W, H, u, s, p } = f
  const L = lifeOf(f.el, f.dur, 1.0, 0.25)
  const ink = colourOf('genz', p, 'marker')
  const at = pointOf(p.point, W, H) ?? { x: W * 0.55, y: H * 0.5 }
  const text = str(p.text, 26)
  const tpx = 0.084 * u
  ctx.font = `700 ${tpx}px ${CAVEAT}`
  track(ctx, 0)
  const tw = ctx.measureText(text).width
  // the words stand off from the subject, toward whichever side has room
  let dx = W / 2 - at.x, dy = H / 2 - at.y
  if (Math.hypot(dx, dy) < 0.12 * u) { dx = -1; dy = -1.2 }
  const d = Math.hypot(dx, dy)
  dx /= d; dy /= d
  if (Math.abs(dy) < 0.45) { dy = dy < 0 ? -0.6 : 0.6; const n = Math.hypot(dx, dy); dx /= n; dy /= n }
  const reach = 0.34 * u
  const lx = Math.max(s.l + tw / 2, Math.min(W - s.r - tw / 2, at.x + dx * reach))
  const ly = Math.max(s.t + tpx, Math.min(H - s.b - tpx * 0.4, at.y + dy * reach))
  const tilt = (lx < at.x ? -1 : 1) * 0.07
  const gone = out3(L.out)
  const drawing = L.el < 0.85
  const rnd = seeded(boil(`arrow:${text}`, f.el, !drawing))
  // the shaft: from under the words toward the subject, bowed, stopping short of it
  const sx = lx + (at.x - lx) * 0.14, sy = ly + (dy < 0 ? tpx * 0.42 : -tpx * 0.95)
  const ex = at.x + dx * 0.1 * u, ey = at.y + dy * 0.1 * u
  // one bow: a curve pulled to one side of the straight line, as a wrist draws it
  const bow = lx < at.x ? -0.3 : 0.3
  const qx = (sx + ex) / 2 + (ey - sy) * bow, qy = (sy + ey) / 2 - (ex - sx) * bow
  const on = (t: number): [number, number] => [(1 - t) ** 2 * sx + 2 * (1 - t) * t * qx + t * t * ex, (1 - t) ** 2 * sy + 2 * (1 - t) * t * qy + t * t * ey]
  const shaft = hand([on(0), on(0.2), on(0.4), on(0.6), on(0.8), on(1)], rnd, 0.0022 * u)
  const lw = 0.0115 * u
  ctx.globalAlpha = 1 - gone
  shade(ctx, u, 0.35, 0.012, 0.002)
  const sk = inOut(win(L.el, 0.28, 0.42))
  penStroke(ctx, shaft, sk, lw, ink)
  // the head: two flicks back from the tip
  const tip = shaft[shaft.length - 1], before = shaft[shaft.length - 4] ?? shaft[0]
  const ang = Math.atan2(tip[1] - before[1], tip[0] - before[0])
  const hl = 0.05 * u
  for (const [side, a0] of [[1, 0.7], [-1, 0.78]] as const) {
    const a = ang + Math.PI - side * 0.5
    const head = hand([[tip[0], tip[1]], [tip[0] + Math.cos(a) * hl * 0.55, tip[1] + Math.sin(a) * hl * 0.55], [tip[0] + Math.cos(a + side * 0.12) * hl, tip[1] + Math.sin(a + side * 0.12) * hl]], rnd, 0.0025 * u, 5)
    penStroke(ctx, head, out3(win(L.el, a0, 0.14)), lw, ink)
  }
  // the words pop in first, tilted
  const k = back(win(L.el, 0, 0.32))
  if (k > 0 && text) {
    ctx.save()
    ctx.translate(lx, ly)
    ctx.rotate(tilt + (drawing ? 0 : (rnd() - 0.5) * 0.012))
    ctx.scale(k, k)
    shade(ctx, u, 0.45, 0.018, 0.003)
    ctx.fillStyle = ink
    ctx.font = `700 ${tpx}px ${CAVEAT}`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'alphabetic'
    ctx.fillText(text, 0, 0)
    ctx.restore()
  }
}

// One marker gesture on a thing or a word: an underline, a circle round it,
// a scribble behind it, or three sparks beside it. With a word, the word is
// written above in the thin handwriting.
function genzScribble(f: F) {
  const { ctx, W, H, u, p } = f
  const L = lifeOf(f.el, f.dur, 0.9, 0.25)
  const ink = colourOf('genz', p, 'pink')
  const at = pointOf(p.point, W, H) ?? { x: W / 2, y: H / 2 }
  const kind = str(p.kind) || 'circle'
  const w = Math.max(0.12, Math.min(0.8, Number(p.width) || 0.4)) * u
  const drawing = L.el < 0.7
  const rnd = seeded(boil(`scribble:${kind}`, f.el, !drawing))
  const gone = out3(L.out)
  ctx.globalAlpha = 1 - gone
  shade(ctx, u, 0.3, 0.01, 0.002)
  const lw = 0.0105 * u
  const k = inOut(win(L.el, 0.05, 0.55))
  if (kind === 'circle') {
    // once round and a bit more, never closing where it began
    const rx = w / 2, ry = w * 0.3, pts: [number, number][] = []
    const turns = 1.14, n = 22, start = -2.5
    for (let i = 0; i <= n; i++) {
      const a = start + (i / n) * turns * Math.PI * 2, grow = 1 + 0.07 * (i / n)
      pts.push([at.x + Math.cos(a) * rx * grow, at.y + Math.sin(a) * ry * grow])
    }
    penStroke(ctx, hand(pts, rnd, 0.005 * u, 6), k, lw, ink)
  } else if (kind === 'scribble') {
    // back and forth behind the thing, like colouring it in quickly
    const n = 7, h = w * 0.2, pts: [number, number][] = []
    for (let i = 0; i <= n; i++) pts.push([at.x - w / 2 + (i / n) * w, at.y + (i % 2 ? -h / 2 : h / 2)])
    ctx.globalAlpha = 0.9 * (1 - gone)
    penStroke(ctx, hand(pts, rnd, 0.006 * u, 6), k, lw * 1.25, ink)
  } else if (kind === 'sparks') {
    // three short flicks fanning out from the point
    for (const [i, a] of [-0.95, -0.45, 0.05].entries()) {
      const r0 = w * 0.16, r1 = w * (i === 1 ? 0.42 : 0.34)
      const pts = hand([[at.x + Math.cos(a) * r0, at.y + Math.sin(a) * r0], [at.x + Math.cos(a) * (r0 + r1) / 2, at.y + Math.sin(a) * (r0 + r1) / 2], [at.x + Math.cos(a) * r1, at.y + Math.sin(a) * r1]], rnd, 0.003 * u, 5)
      penStroke(ctx, pts, out3(win(L.el, 0.05 + i * 0.09, 0.22)), lw, ink)
    }
  } else {
    // an underline that doubles back: there, and most of the way home
    const y = at.y, pts: [number, number][] = [
      [at.x - w / 2, y + 0.004 * u], [at.x - w * 0.15, y - 0.006 * u], [at.x + w * 0.2, y + 0.003 * u], [at.x + w / 2, y - 0.004 * u],
      [at.x + w * 0.42, y + 0.02 * u], [at.x + w * 0.05, y + 0.016 * u], [at.x - w * 0.3, y + 0.024 * u],
    ]
    penStroke(ctx, hand(pts, rnd, 0.004 * u, 8), k, lw, ink)
  }
  const text = str(p.text, 22)
  if (text) {
    const tk = back(win(L.el, 0.3, 0.3))
    if (tk > 0) {
      const tpx = 0.07 * u
      ctx.save()
      ctx.translate(at.x, at.y - (kind === 'circle' ? w * 0.3 : kind === 'scribble' ? w * 0.1 : 0) - 0.035 * u)
      ctx.rotate(-0.05)
      ctx.scale(tk, tk)
      shade(ctx, u, 0.45, 0.016, 0.003)
      ctx.fillStyle = COLLECTIONS.genz.colours.marker
      ctx.font = `400 ${tpx}px ${REENIE}`
      track(ctx, 0)
      ctx.textAlign = 'center'
      ctx.textBaseline = 'alphabetic'
      ctx.fillText(text, 0, 0)
      ctx.restore()
    }
  }
}

// ---- the one way in ----------------------------------------------------------------------------

const DRAW: Record<AssetId, (f: F) => void> = {
  'nyc.masthead': nycMasthead, 'nyc.location': nycLocation, 'kr.subtitle': krSubtitle, 'kr.note': krNote,
  'diary.timestamp': diaryTimestamp, 'diary.viewfinder': diaryViewfinder, 'film.border': filmBorder, 'film.freeze': filmFreeze,
  'genz.arrow': genzArrow, 'genz.scribble': genzScribble,
}

/** Draw one asset `el` seconds into a life of `dur` seconds, over whatever is
 *  already on the canvas (it doesn't clear). Parameters left out take the
 *  asset's defaults. Outside its life, or for an id that doesn't exist, nothing. */
export function drawAsset(ctx: Ctx, W: number, H: number, id: AssetId, params: AssetParams | null, el: number, dur?: number): void {
  const draw = DRAW[id]
  const d = dur ?? LIFE[id]
  if (!draw || el < 0 || el >= d) return
  ctx.save()
  draw({ ctx, W, H, u: Math.min(W, H), s: safe(W, H), el, dur: d, p: { ...DEFAULTS[id], ...(params ?? {}) } })
  ctx.restore()
  track(ctx, 0)
}

/** How long an asset is still arriving, and leaving (seconds): between the two it holds. */
const MOVES: Record<AssetId, [number, number]> = {
  'nyc.masthead': [1.5, 0.45], 'nyc.location': [1.3, 0.4], 'kr.subtitle': [2.0, 0.6], 'kr.note': [1.5, 0.5],
  'diary.timestamp': [0.22, 0.08], 'diary.viewfinder': [0.12, 0.08], 'film.border': [0.27, 0.27], 'film.freeze': [1.5, 0.35],
  'genz.arrow': [1.0, 0.25], 'genz.scribble': [0.9, 0.25],
}

/** Identical keys draw identical pixels, so an exporter renders one picture
 *  per run of equal keys. This is the asset's real rendering cost: a title
 *  costs its entrance and its exit and then one held picture; a hand-drawn
 *  line is redrawn BOIL_FPS times a second; the viewfinder's counter changes
 *  every frame. registry.json's `cost` says the same in words. */
export function assetKey(id: AssetId, params: AssetParams | null, el: number, dur?: number, fps = 30): string {
  const d = dur ?? LIFE[id]
  if (el < 0 || el >= d) return ''
  const p = { ...DEFAULTS[id], ...(params ?? {}) }
  const [intro, outro] = MOVES[id]
  const k = Math.min(1, (d * 0.55) / Math.max(0.01, intro))
  const moving = el < intro * k + 1 / fps || d - el <= Math.min(outro, d * 0.2) + 1 / fps
  if (id === 'diary.viewfinder') return `${id}:${Math.round(el * fps)}`
  if (moving) return `${id}:${Math.round(el * fps)}`
  if (id === 'genz.arrow' || id === 'genz.scribble') return `${id}:b${Math.floor(el * BOIL_FPS) % 3}`
  if (id === 'film.border' && p.weave) return `${id}:w${Math.floor(el * WEAVE_FPS)}`
  return `${id}:hold`
}

/** How many different pictures an export draws for one use of an asset. */
export function picturesFor(id: AssetId, params: AssetParams | null, dur?: number, fps = 30): number {
  const d = dur ?? LIFE[id]
  const keys = new Set<string>()
  for (let f = 0; f < Math.round(d * fps); f++) keys.add(assetKey(id, params, f / fps, d, fps))
  return keys.size
}
