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

// A mood (backend moods.py, tests/test_moods.py): the look leaned for the video, a part or a shot.
import { moodAt, moodCss, moodId, moodsOf } from './toneView.ts'

// moods.numbers({warm: 2, punch: 1}) and moods.apply([0.5, 0.5, 0.5], that) from the backend
const m = { p: 1.0, r: 1.07, b: 0.93, k: 1.07, s: 1.08 }

test('the mood is the backend formula', () => {
  const [r, g, b] = moodAt(m, [0.5, 0.5, 0.5])
  assert.ok(Math.abs(r - 0.5400236) < 1e-4 && Math.abs(g - 0.49957755) < 1e-4 && Math.abs(b - 0.45913157) < 1e-4, `${r} ${g} ${b}`)
})

test('a grey stays grey when only light and punch move; black and white stay put', () => {
  const [r, g, b] = moodAt({ p: 0.925, r: 1, b: 1, k: 0.93, s: 0.92 }, [0.4, 0.4, 0.4])
  assert.ok(Math.abs(r - g) < 1e-9 && Math.abs(g - b) < 1e-9)
  assert.deepEqual(moodAt({ p: 1, r: 1, b: 1, k: 1.14, s: 1.16 }, [0, 0, 0]), [0, 0, 0])
  assert.deepEqual(moodAt({ p: 1, r: 1, b: 1, k: 1.14, s: 1.16 }, [1, 1, 1]), [1, 1, 1])
})

test('no lean has no filter; the same numbers share one', () => {
  assert.equal(moodCss(undefined), '')
  assert.equal(moodCss(m), `url(#${moodId(m)})`)
  assert.equal(moodsOf([{ mood: m }, { mood: { ...m } }, {}]).length, 1)
})
