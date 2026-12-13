// Moving and sizing a shot's picture by hand on the preview gives the same
// board transform the Clip tab's sliders and export._placed use.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { baseRect, movedBy, placedBox, placeLine, settled, sizedBy } from './placeView.ts'

test('the picture as shown: fitted inside the frame, or the frame when it fills it', () => {
  assert.deepEqual(baseRect(320, 180, 1080, 1920), { w: 101.25, h: 180 })   // upright clip in a wide frame
  assert.deepEqual(baseRect(320, 180, 1080, 1920, 0, true), { w: 320, h: 180 })
  assert.deepEqual(baseRect(320, 180, 1080, 1920, 90), { w: 320, h: 180 })  // turned a quarter, it fits wide
})

test('the box follows her transform: moved by shares of the frame, sized about its centre', () => {
  const b = placedBox(400, 200, { w: 400, h: 200 }, { x: 0.25, y: -0.1, scale: 0.5, angle: 30 })
  assert.deepEqual(b, { cx: 300, cy: 80, w: 200, h: 100, angle: 30 })
  assert.deepEqual(placedBox(400, 200, { w: 400, h: 200 }, null), { cx: 200, cy: 100, w: 400, h: 200, angle: 0 })
})

test('dragging moves it by the share of the frame dragged, and snaps back to the middle', () => {
  assert.deepEqual(movedBy(null, 100, -50, 400, 200), { x: 0.25, y: -0.25 })
  assert.deepEqual(movedBy({ x: 0.25, scale: 0.5 }, -98, 3, 400, 200), { x: 0, y: 0, scale: 0.5 })   // within 2% of the middle
  assert.equal(movedBy(null, 9999, 0, 400, 200).x, 1)   // never further than a whole frame
})

test('a corner pulled out grows it, pulled in shrinks it, as far from the centre as the hand went', () => {
  assert.equal(sizedBy(null, 100, 200).scale, 2)
  assert.equal(sizedBy({ scale: 2 }, 100, 25).scale, 0.5)
  assert.equal(sizedBy(null, 100, 101).scale, 1)        // close to its own size snaps to it
  assert.equal(sizedBy(null, 100, 1).scale, 0.1)        // never smaller than a tenth
  assert.equal(sizedBy(null, 10, 1000).scale, 4)        // never more than four times
  assert.deepEqual(sizedBy({ x: 0.2 }, 100, 50), { x: 0.2, scale: 0.5 })   // where it sits is kept
})

test('back where it started is no transform; the History line says what changed', () => {
  assert.equal(settled({ x: 0, y: 0, scale: 1 }), null)
  assert.deepEqual(settled({ x: 0.1 }), { x: 0.1 })
  assert.equal(placeLine(3, null, { scale: 0.5 }), 'Shot 3 at 50% of its size')
  assert.equal(placeLine(3, null, { x: 0.2 }), "You moved shot 3's picture on the preview")
  assert.equal(placeLine(3, { x: 0.2 }, null), "Shot 3's picture is back in the middle, at its own size")
})
