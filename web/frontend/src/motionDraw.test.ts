// Motion designs, drawn: every design (the backend's own samples,
// motionSamples.test-data.json, kept equal to motion.catalogue() by
// tests/test_motion.py) in both frame shapes, once settled, keeps its words
// inside the safe area and every mark inside the frame; a design is a pure
// function of time; its export keys move while it arrives and leaves and hold
// in between; a design switched off draws nothing and takes no frames; typed
// words and drawn lines grow with time; a dragged design sits where it was
// dropped.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { drawGraphics, graphicFrames, graphicsKey } from './graphicDraw.ts'
import { drawMotion, motionKey, sampleMotion, settledAt } from './motionDraw.ts'
import { safe } from './overlayDraw.ts'
import type { Graphic, MotionDesign } from './types'

type Pt = [number, number]
type Call = { op: string; pts: Pt[]; text?: string }

// A canvas that remembers where everything landed, through every transform.
function recorder() {
  let m = [1, 0, 0, 1, 0, 0]
  const stack: number[][] = []
  const calls: Call[] = []
  const at = (x: number, y: number): Pt => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]
  const note = (op: string, pts: Pt[], text?: string) => calls.push({ op, pts: pts.map(([x, y]) => at(x, y)), text })
  const state: Record<string, unknown> = { font: '10px x', letterSpacing: '0px', lineWidth: 1, textAlign: 'left', textBaseline: 'alphabetic', globalAlpha: 1 }
  const own: Record<string, (...a: number[]) => unknown> = {
    save: () => { stack.push([...m]) },
    restore: () => { m = stack.pop() ?? [1, 0, 0, 1, 0, 0] },
    translate: (x, y) => { m = [m[0], m[1], m[2], m[3], m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]] },
    scale: (a, b) => { m = [m[0] * a, m[1] * a, m[2] * b, m[3] * b, m[4], m[5]] },
    rotate: (r) => {
      const c = Math.cos(r), s = Math.sin(r)
      m = [m[0] * c + m[2] * s, m[1] * c + m[3] * s, -m[0] * s + m[2] * c, -m[1] * s + m[3] * c, m[4], m[5]]
    },
    moveTo: (x, y) => note('path', [[x, y]]),
    lineTo: (x, y) => note('path', [[x, y]]),
    arc: (x, y, r) => note('path', [[x - r, y - r], [x + r, y + r]]),
    rect: (x, y, w, h) => note('clip', [[x, y], [x + w, y + h]]),
    fillRect: (x, y, w, h) => note('rect', [[x, y], [x + w, y + h]]),
  }
  const px = () => parseFloat(/(\d+(?:\.\d+)?)px/.exec(String(state.font))?.[1] ?? '10')
  const ls = () => parseFloat(String(state.letterSpacing)) || 0
  const ctx: Record<string, unknown> = new Proxy(state, {
    get(t, k: string) {
      if (k === 'measureText') return (s: string) => ({ width: s.length * px() * 0.56 + Math.max(0, s.length - 1) * ls() })
      if (k === 'fillText') {
        return (s: string, x: number, y: number) => {
          if (!s.trim()) return
          const w = s.length * px() * 0.56 + Math.max(0, s.length - 1) * ls(), h = px()
          const x0 = t.textAlign === 'center' ? x - w / 2 : t.textAlign === 'right' ? x - w : x
          note('text', [[x0, y - h * 0.8], [x0 + w, y - h * 0.8], [x0, y + h * 0.2], [x0 + w, y + h * 0.2]], s)
        }
      }
      if (k in own) return own[k]
      if (k in t) return t[k]
      return () => {}
    },
    set(t, k: string, v) { t[k] = v; return true },
    has: () => true,
  })
  return { ctx: ctx as unknown as CanvasRenderingContext2D, calls }
}

const DESIGNS: MotionDesign[] = JSON.parse(readFileSync(new URL('./motionSamples.test-data.json', import.meta.url), 'utf8'))
const SHAPES: [string, number, number][] = [['vertical', 1080, 1920], ['wide', 1920, 1080]]
const on = (d: MotionDesign): Graphic => ({ ...sampleMotion(d.id, d.sample!, d.dur), id: `g-${d.id}` })
const draw = (g: Graphic, W: number, H: number, t: number) => {
  const r = recorder()
  drawMotion(r.ctx, W, H, g, t)
  return r.calls
}

test('every design, once settled, keeps its words in the safe area and its marks in the frame', () => {
  assert.equal(DESIGNS.length, 11)
  for (const d of DESIGNS) {
    for (const [shape, W, H] of SHAPES) {
      const g = on(d)
      const t = Math.min(d.dur * 0.7, settledAt(g.comp!) + 0.05)
      const calls = draw(g, W, H, t)
      assert.ok(calls.some((c) => c.op === 'text' || c.op === 'path'), `${d.id} ${shape}: draws something`)
      const m = safe(W, H)
      for (const c of calls) {
        if (c.op === 'clip') continue   // a wipe's window, not a mark
        for (const [x, y] of c.pts) {
          assert.ok(x >= -1 && x <= W + 1 && y >= -1 && y <= H + 1, `${d.id} ${shape}: ${c.op} at ${x.toFixed(0)},${y.toFixed(0)} is off the frame`)
          if (c.op === 'text' && d.sample!.align !== 'point') {
            assert.ok(x >= m.l - 2 && x <= W - m.r + 2 && y >= m.t - 2 && y <= H - m.b + 2,
              `${d.id} ${shape}: “${c.text}” leaves the safe area at ${x.toFixed(0)},${y.toFixed(0)}`)
          }
        }
      }
    }
  }
})

test('a design is a pure function of time: any frame, any order, the same drawing', () => {
  for (const d of DESIGNS) {
    const g = on(d)
    const a = JSON.stringify(draw(g, 1080, 1920, 0.9))
    draw(g, 1080, 1920, 2.4)
    draw(g, 1080, 1920, 0.1)
    assert.equal(JSON.stringify(draw(g, 1080, 1920, 0.9)), a, d.id)
  }
})

test('export keys move while it arrives and leaves, and hold in between', () => {
  for (const d of DESIGNS) {
    const g = on(d)
    const s = settledAt(g.comp!)
    const intro = [0.1, 0.1 + 1 / 30].map((t) => motionKey(g, t, 30))
    assert.notEqual(intro[0], intro[1], `${d.id}: arriving, each frame its own`)
    const held = Math.min(d.dur * 0.72, s + 0.1)
    if (held < d.dur - (g.comp!.out ?? 0.5) - 0.1) {
      assert.equal(motionKey(g, held, 30), motionKey(g, held + 2 / 30, 30), `${d.id}: settled, one picture`)
    }
    assert.notEqual(motionKey(g, d.dur - 0.1, 30), motionKey(g, d.dur - 0.1 + 1 / 30, 30), `${d.id}: leaving`)
  }
})

test('switched off: nothing drawn, no key, no frames', () => {
  const g = { ...on(DESIGNS[0]), off: true }
  const r = recorder()
  drawGraphics(r.ctx, 1080, 1920, [g], 1.5)
  assert.equal(r.calls.length, 0)
  assert.equal(graphicsKey([g], 1.5), '')
  assert.deepEqual(graphicFrames([g], 30, 10), [])
  assert.ok(graphicFrames([{ ...g, off: false }], 30, 10).length > 0)
})

test('typed words and drawn lines grow with time', () => {
  const outro = on(DESIGNS.find((d) => d.id === 'outro')!)
  const typed = (t: number) => draw(outro, 1080, 1920, t).filter((c) => c.op === 'text').map((c) => c.text).join('')
  assert.ok(typed(0.35).length < typed(1.0).length, `${typed(0.35)} / ${typed(1.0)}`)
  const doodle = on(DESIGNS.find((d) => d.id === 'doodle')!)
  const reach = (t: number) => draw(doodle, 1080, 1920, t).filter((c) => c.op === 'path').length
  assert.ok(reach(0.3) < reach(0.9), `${reach(0.3)} / ${reach(0.9)}`)
})

test('a dragged design sits where it was dropped, the same size', () => {
  const g = on(DESIGNS.find((d) => d.id === 'margin')!)
  const t = settledAt(g.comp!) + 0.05
  const r = recorder()
  const box = drawMotion(r.ctx, 1080, 1920, { ...g, place: { x: 0.5, y: 0.3, scale: 1 } }, t)!
  assert.ok(Math.abs(box.x + box.w / 2 - 540) < 3 && Math.abs(box.y + box.h / 2 - 576) < 3, JSON.stringify(box))
  const big = drawMotion(recorder().ctx, 1080, 1920, { ...g, size: 1.2 }, t)!
  const usual = drawMotion(recorder().ctx, 1080, 1920, g, t)!
  assert.ok(Math.abs((big.w - 0.03 * 1080 * 1.2) / (usual.w - 0.03 * 1080) - 1.2) < 0.05, `${big.w} vs ${usual.w}`)
  // too big for the frame: drawn as large as fits, never past the safe area
  const huge = drawMotion(recorder().ctx, 1080, 1920, { ...g, size: 3 }, t)!
  const m = safe(1080, 1920)
  assert.ok(huge.x + huge.w <= 1080 - m.r + 0.04 * 1080 && huge.x >= m.l - 0.04 * 1080, JSON.stringify(huge))
})
