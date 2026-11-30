import { test } from 'node:test'
import assert from 'node:assert/strict'
import { toneAt, toneCss, toneId, tonesOf } from './toneView.ts'

// The player's match follows the export's (backend match.py, tests/test_match.py):
// out = gain * in ** p per channel, the same numbers in the SVG filter and in ffmpeg's lutrgb.

const t = { p: 0.8, r: 1.05, b: 0.95 }

test('the transfer is the backend formula', () => {
  // match.apply([0.25, 0.25, 0.25], {p: 0.8, r: 1.05, b: 0.95}) in tests/test_match.py
  assert.ok(Math.abs(toneAt(t, 0.25, 'r') - 1.05 * 0.25 ** 0.8) < 1e-9)
  assert.ok(Math.abs(toneAt(t, 0.25, 'g') - 0.25 ** 0.8) < 1e-9)
  assert.ok(Math.abs(toneAt(t, 0.25, 'b') - 0.95 * 0.25 ** 0.8) < 1e-9)
})

test('black stays black, and nothing leaves 0..1', () => {
  assert.equal(toneAt(t, 0, 'r'), 0)
  assert.equal(toneAt({ p: 0.72, r: 1.14, b: 1.14 }, 1, 'r'), 1)
})

test('a shot as filmed has no filter; the same numbers share one', () => {
  assert.equal(toneCss(null), '')
  assert.equal(toneCss(t), `url(#${toneId(t)})`)
  assert.equal(tonesOf([{ tone: t }, { tone: { ...t } }, {}, { tone: { p: 1.1, r: 1, b: 1 } }]).length, 2)
})
