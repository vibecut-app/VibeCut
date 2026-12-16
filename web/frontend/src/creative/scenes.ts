// Stand-in footage for the gallery: four plates drawn in code, because every
// real clip on this machine shows a creator's face and nothing of theirs may
// be committed. They are only something for an asset to sit over: flat
// shapes, soft light, a clear subject at a known point. Never exported.

type Ctx = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D
export type SceneId = 'street' | 'table' | 'window' | 'night'
/** Where the subject of each plate is, for assets that point at something (0–1). */
export const SUBJECT: Record<SceneId, { x: number; y: number }> = {
  street: { x: 0.62, y: 0.5 }, table: { x: 0.5, y: 0.52 }, window: { x: 0.36, y: 0.6 }, night: { x: 0.56, y: 0.46 },
}

function rnd(seed: number) {
  let h = seed | 0
  return () => { h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); h ^= h >>> 16; return (h >>> 0) / 4294967296 }
}
function sky(ctx: Ctx, W: number, H: number, stops: [number, string][]) {
  const g = ctx.createLinearGradient(0, 0, 0, H)
  for (const [at, c] of stops) g.addColorStop(at, c)
  ctx.fillStyle = g
  ctx.fillRect(0, 0, W, H)
}

function street(ctx: Ctx, W: number, H: number) {
  // late afternoon between buildings: a pale sky, two walls of windows, a figure on the pavement
  sky(ctx, W, H, [[0, '#c9d4dc'], [0.45, '#e8d9c6'], [0.62, '#d9b99a']])
  const r = rnd(7)
  const u = Math.min(W, H)
  const tower = (x: number, w: number, top: number, col: string, lit: string) => {
    ctx.fillStyle = col
    ctx.fillRect(x, top, w, H - top)
    const cw = u * 0.034, ch = u * 0.05
    for (let yy = top + ch * 0.6; yy < H * 0.74; yy += ch) {
      for (let xx = x + cw * 0.5; xx < x + w - cw * 0.6; xx += cw) {
        ctx.fillStyle = r() < 0.2 ? lit : 'rgba(255,255,255,0.07)'
        ctx.fillRect(xx, yy, cw * 0.5, ch * 0.56)
      }
    }
  }
  tower(0, W * 0.3, H * 0.08, '#4f4a4a', '#f2c98c')
  tower(W * 0.24, W * 0.14, H * 0.24, '#6a605b', '#f6d9a8')
  tower(W * 0.74, W * 0.26, H * 0.14, '#3f3d42', '#f2c98c')
  tower(W * 0.62, W * 0.14, H * 0.3, '#7a6c63', '#f6d9a8')
  ctx.fillStyle = '#2d2b2e'
  ctx.fillRect(0, H * 0.74, W, H * 0.26)
  ctx.fillStyle = '#3a373a'
  ctx.beginPath()
  ctx.moveTo(W * 0.36, H * 0.74); ctx.lineTo(W * 0.6, H * 0.74); ctx.lineTo(W * 0.95, H); ctx.lineTo(W * 0.05, H)
  ctx.fill()
  // someone walking away, in a long coat
  const px = SUBJECT.street.x * W, py = SUBJECT.street.y * H, s = u * 0.11
  ctx.fillStyle = '#1c1a1c'
  ctx.beginPath(); ctx.arc(px, py - s * 0.2, s * 0.26, 0, Math.PI * 2); ctx.fill()
  ctx.beginPath(); ctx.roundRect(px - s * 0.42, py + s * 0.1, s * 0.84, s * 2.3, s * 0.3); ctx.fill()
  ctx.fillStyle = '#b5553c'
  ctx.fillRect(px - s * 0.42, py + s * 0.5, s * 0.84, s * 0.2)
}

function table(ctx: Ctx, W: number, H: number) {
  // a café table from above: wood, a cup and saucer, a plate, a folded paper
  const u = Math.min(W, H)
  ctx.fillStyle = '#b08a63'
  ctx.fillRect(0, 0, W, H)
  const r = rnd(3)
  for (let i = 0; i < 26; i++) {
    ctx.fillStyle = `rgba(70,45,25,${0.04 + r() * 0.06})`
    ctx.fillRect(0, r() * H, W, u * (0.004 + r() * 0.012))
  }
  const cx = SUBJECT.table.x * W, cy = SUBJECT.table.y * H
  const disc = (x: number, y: number, rad: number, col: string) => { ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2); ctx.fill() }
  disc(cx + u * 0.012, cy + u * 0.016, u * 0.165, 'rgba(40,25,10,0.28)')
  disc(cx, cy, u * 0.16, '#efe9df')
  disc(cx, cy, u * 0.1, '#e2dbcf')
  disc(cx, cy, u * 0.088, '#a8845c')
  disc(cx - u * 0.02, cy - u * 0.015, u * 0.03, '#e9d9bd')
  ctx.strokeStyle = '#efe9df'; ctx.lineWidth = u * 0.03; ctx.lineCap = 'round'
  ctx.beginPath(); ctx.arc(cx + u * 0.13, cy, u * 0.04, -1.2, 1.2); ctx.stroke()
  // a plate with something on it, up and to the left; a newspaper corner below
  disc(cx - u * 0.3, cy - u * 0.36, u * 0.15, '#f3efe8')
  disc(cx - u * 0.3, cy - u * 0.36, u * 0.075, '#d9a15c')
  ctx.save()
  ctx.translate(cx + u * 0.26, cy + u * 0.42); ctx.rotate(-0.2)
  ctx.fillStyle = '#e9e6de'; ctx.fillRect(-u * 0.2, -u * 0.13, u * 0.4, u * 0.26)
  ctx.fillStyle = 'rgba(30,30,30,0.5)'
  for (let i = 0; i < 6; i++) ctx.fillRect(-u * 0.17, -u * 0.1 + i * u * 0.035, u * (0.2 + r() * 0.13), u * 0.008)
  ctx.restore()
}

function windowLight(ctx: Ctx, W: number, H: number) {
  // a bedroom wall in the morning: a slab of window light, a plant, a mug on a sill
  const u = Math.min(W, H)
  ctx.fillStyle = '#d6cbbd'
  ctx.fillRect(0, 0, W, H)
  ctx.fillStyle = 'rgba(255,244,222,0.75)'
  ctx.beginPath()
  ctx.moveTo(W * 0.42, H * 0.1); ctx.lineTo(W * 0.92, H * 0.2); ctx.lineTo(W * 0.86, H * 0.66); ctx.lineTo(W * 0.36, H * 0.56)
  ctx.fill()
  ctx.strokeStyle = '#d6cbbd'; ctx.lineWidth = u * 0.012
  ctx.beginPath(); ctx.moveTo(W * 0.67, H * 0.15); ctx.lineTo(W * 0.61, H * 0.61); ctx.moveTo(W * 0.39, H * 0.33); ctx.lineTo(W * 0.89, H * 0.43); ctx.stroke()
  ctx.fillStyle = '#b9a892'
  ctx.fillRect(0, H * 0.74, W, H * 0.26)
  ctx.fillStyle = '#a3927c'
  ctx.fillRect(0, H * 0.74, W, u * 0.012)
  const px = SUBJECT.window.x * W, py = SUBJECT.window.y * H
  ctx.fillStyle = '#8f5f44'
  ctx.beginPath(); ctx.moveTo(px - u * 0.07, py + u * 0.06); ctx.lineTo(px + u * 0.07, py + u * 0.06); ctx.lineTo(px + u * 0.055, py + u * 0.2); ctx.lineTo(px - u * 0.055, py + u * 0.2); ctx.fill()
  ctx.fillStyle = '#5c7a57'
  for (const [a, l] of [[-1.9, 0.2], [-1.5, 0.26], [-1.1, 0.19], [-2.4, 0.15], [-0.7, 0.14]] as const) {
    ctx.save(); ctx.translate(px, py + u * 0.06); ctx.rotate(a + Math.PI / 2)
    ctx.beginPath(); ctx.ellipse(0, -u * l * 0.5, u * 0.03, u * l * 0.5, 0, 0, Math.PI * 2); ctx.fill(); ctx.restore()
  }
  ctx.fillStyle = '#f4f0e8'
  ctx.beginPath(); ctx.roundRect(W * 0.7, H * 0.74 - u * 0.09, u * 0.08, u * 0.09, u * 0.012); ctx.fill()
}

function night(ctx: Ctx, W: number, H: number) {
  // a street after dark: out-of-focus lights, a lit shopfront, wet ground
  const u = Math.min(W, H)
  sky(ctx, W, H, [[0, '#0d1220'], [0.6, '#1a1c2a'], [1, '#141219']])
  const r = rnd(11)
  const cols = ['#ffcf8a', '#ff8f6b', '#9fd0ff', '#ffe9b8', '#ff6f91']
  for (let i = 0; i < 26; i++) {
    const x = r() * W, y = H * (0.18 + r() * 0.5), rad = u * (0.02 + r() * 0.05)
    ctx.globalAlpha = 0.16 + r() * 0.3
    ctx.fillStyle = cols[Math.floor(r() * cols.length)]
    ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2); ctx.fill()
  }
  ctx.globalAlpha = 1
  const px = SUBJECT.night.x * W, py = SUBJECT.night.y * H
  ctx.fillStyle = '#f3c77a'
  ctx.fillRect(px - u * 0.2, py - u * 0.14, u * 0.4, u * 0.3)
  ctx.fillStyle = '#1b1820'
  ctx.fillRect(px - u * 0.2, py - u * 0.2, u * 0.4, u * 0.06)
  ctx.fillRect(px - u * 0.01, py - u * 0.14, u * 0.02, u * 0.3)
  ctx.fillStyle = '#ff5c7a'
  ctx.fillRect(px - u * 0.13, py - u * 0.185, u * 0.26, u * 0.03)
  ctx.fillStyle = 'rgba(243,199,122,0.2)'
  ctx.beginPath(); ctx.moveTo(px - u * 0.2, py + u * 0.16); ctx.lineTo(px + u * 0.2, py + u * 0.16); ctx.lineTo(px + u * 0.34, H); ctx.lineTo(px - u * 0.34, H); ctx.fill()
  ctx.fillStyle = '#0c0b10'
  ctx.beginPath(); ctx.arc(px + u * 0.06, py + u * 0.02, u * 0.03, 0, Math.PI * 2); ctx.fill()
  ctx.beginPath(); ctx.roundRect(px + u * 0.022, py + u * 0.05, u * 0.076, u * 0.17, u * 0.03); ctx.fill()
}

const PLATES: Record<SceneId, (ctx: Ctx, W: number, H: number) => void> = { street, table, window: windowLight, night }
const cache = new Map<string, HTMLCanvasElement>()

/** A plate at this size, drawn once and kept. */
export function scene(id: SceneId, W: number, H: number): HTMLCanvasElement {
  const key = `${id}:${W}x${H}`
  let c = cache.get(key)
  if (!c) {
    c = document.createElement('canvas')
    c.width = W; c.height = H
    const ctx = c.getContext('2d')!
    PLATES[id](ctx, W, H)
    cache.set(key, c)
  }
  return c
}
