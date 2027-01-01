// The guard on VibeCut's default typography (sarah, 2027-01-01, replacing
// every earlier rule): every word the app puts on a video by itself, whatever
// its kind and whatever the look, is one regular sans, small, lowercase, with
// natural spacing, white with a subtle soft shadow, low in the frame, and
// only fades. Capitals, wide tracking, serifs, script, bold, italics, edges,
// boxes, bars and moving entrances exist only when picked by hand. If this
// fails, a default has crept back: fix the default, not the test.
import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { QUIET_FACE } from './captionFonts.ts'
import { drawOverlays, HEADING_DEFAULT, safe } from './overlayDraw.ts'
import type { HeadingLook, Overlay, OverlayKind, OverlayStyle } from './types'

const BASE: OverlayStyle = { font: 'Clean', color: '#ffffff', accent: '#b9d9eb', captions: 'bottom', backing: 'shadow' }
const LOOKS = readdirSync(new URL('../../backend/looks', import.meta.url)).filter((f) => f.endsWith('.json')).map((f) => f.slice(0, -5))
const KINDS: OverlayKind[] = ['title', 'heading', 'part', 'caption', 'name', 'date', 'end']
const line = (kind: OverlayKind, extra: Partial<Overlay> = {}): Overlay => ({
  id: kind, kind, text: 'First Coffee', sub: 'Morningside Heights', pos: 'bottom-left', size: 'M', anim: 'fade', dur: 3,
  anchor: { to: 'edit' }, at: 0, start: 0, end: 3, shown_end: 3, ...extra,
})

type Mark = { text: string; font: string; px: number; fill: string; track: number; shadow: string; x: number; y: number; align: string }
function draw(o: Overlay, style: OverlayStyle, W: number, H: number, t = 1.5) {
  const words: Mark[] = [], shapes: string[] = [], moved: string[] = []
  let m = [1, 0, 0, 1, 0, 0]
  const stack: number[][] = []
  const ctx = {
    font: '', textAlign: 'left', textBaseline: 'top', globalAlpha: 1, fillStyle: '', strokeStyle: '', lineWidth: 1, lineJoin: 'miter',
    letterSpacing: '0px', shadowColor: '', shadowBlur: 0, shadowOffsetX: 0, shadowOffsetY: 0,
    clearRect() {}, beginPath() {}, fill() { shapes.push('fill') }, fillRect() { shapes.push('rect') }, roundRect() {},
    stroke() { shapes.push('stroke') }, strokeText() { shapes.push('edge') }, moveTo() {}, lineTo() {},
    save() { stack.push([...m]) }, restore() { m = stack.pop()! },
    translate(x: number, y: number) { m = [m[0], 0, 0, m[3], m[0] * x + m[4], m[3] * y + m[5]] },
    scale(a: number, b: number) { if (a !== 1 || b !== 1) moved.push('scale'); m = [m[0] * a, 0, 0, m[3] * b, m[4], m[5]] },
    rotate(r: number) { if (r) moved.push('rotate') },
    createLinearGradient() { shapes.push('gradient'); return { addColorStop() {} } },
    measureText(s: string) { return { width: s.length * parseFloat(/([\d.]+)px/.exec(ctx.font)![1]) * 0.5 } },
    fillText(text: string, x: number, y: number) {
      words.push({ text, font: ctx.font, px: parseFloat(/([\d.]+)px/.exec(ctx.font)![1]), fill: String(ctx.fillStyle),
        track: parseFloat(ctx.letterSpacing), shadow: String(ctx.shadowColor), x: m[0] * x + m[4], y: m[3] * y + m[5], align: ctx.textAlign })
    },
  }
  drawOverlays(ctx as unknown as CanvasRenderingContext2D, W, H, [o], style, [], t)
  return { words, shapes, moved }
}

for (const [W, H] of [[1080, 1920], [1920, 1080]] as const) {
  test(`every kind of words, under every look, is the one quiet style (${W}x${H})`, () => {
    const fonts = new Set<string>()
    for (const look of [null, ...LOOKS]) for (const kind of KINDS) {
      const style = { ...BASE, look, motion: look ? { beat_lock: true } : null } as OverlayStyle
      const { words, shapes, moved } = draw(line(kind), style, W, H)
      const at = `${kind} under ${look ?? 'no look'}`
      assert.equal(words.length, 2, at)
      assert.deepEqual(shapes, [], `${at}: an edge, box, bar or gradient`)
      assert.deepEqual(moved, [], at)
      for (const w of words) {
        assert.equal(w.text, w.text.toLowerCase(), `${at}: capitals`)
        assert.ok(!w.track, `${at}: spaced letters (${w.track})`)
        assert.match(w.font, /^400 /, `${at}: ${w.font}`)
        assert.ok(!/italic|cursive|Garamond|Playfair|Georgia|Times|Pacifico|Caveat/i.test(w.font), `${at}: ${w.font}`)
        assert.equal(w.fill, '#ffffff', at)
        assert.match(w.shadow, /^rgba\(0,0,0,0\.[1-5]/, `${at}: shadow ${w.shadow}`)
        assert.ok(w.px <= 0.045 * Math.min(W, H) && w.px >= 0.03 * Math.min(W, H), `${at}: ${w.px} px`)
        assert.ok(w.align === 'left' && Math.abs(w.x - safe(W, H).l) < 2 && w.y > H * 0.6, `${at}: at ${w.x}, ${w.y}`)
        fonts.add(w.font.replace(/[\d.]+px/, ''))
      }
    }
    assert.equal(fonts.size, 1, `one face in the whole video: ${[...fonts].join(' | ')}`)
  })
}

test('words only fade in and out: no frame of the entrance moves, grows or turns', () => {
  for (const kind of KINDS) {
    const still = draw(line(kind), BASE, 1080, 1920, 1.5)
    for (const t of [0.04, 0.1, 0.2, 0.3, 2.9]) {
      const now = draw(line(kind), BASE, 1080, 1920, t)
      assert.deepEqual(now.moved, [], `${kind} at ${t}`)
      assert.deepEqual(now.words.map((w) => [w.x, w.y]), still.words.map((w) => [w.x, w.y]), `${kind} at ${t}`)
    }
  }
})

test('over a pale picture the shadow deepens; still no edge and no box', () => {
  const { words, shapes } = draw(line('caption', { halo: 'rgba(0,0,0,0.6)' }), BASE, 1080, 1920)
  assert.deepEqual(shapes, [])
  assert.ok(words.every((w) => w.fill === '#ffffff'))
})

test('the defaults are named once, and the backend agrees', () => {
  const py = readFileSync(new URL('../../backend/overlays.py', import.meta.url), 'utf8')
  assert.equal(HEADING_DEFAULT, 'plain')
  assert.ok(py.includes(`QUIET_FACE = "${QUIET_FACE}"`))
})

test('decorative designs are kept, and draw only when picked by hand', () => {
  for (const look of ['spaced', 'script', 'serif', 'bold'] as HeadingLook[]) {
    assert.notEqual(draw(line('heading', { look }), BASE, 1080, 1920).words[0].font, draw(line('heading'), BASE, 1080, 1920).words[0].font)
  }
  assert.ok(draw(line('caption'), { ...BASE, template: 'outlined' }, 1080, 1920).shapes.includes('edge'))
})
