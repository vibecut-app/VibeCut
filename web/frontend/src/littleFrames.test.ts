// Picking a frame brings it into focus and every frame moves; the cursor's
// lean is held to -1..1 so a pointer far away never throws a frame off.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { bringForward, lean, SLOTS } from './littleFrames.ts'

test('the picked frame comes into focus and every frame moves', () => {
  const before = [0, 1, 2, 3, 4]
  const after = bringForward(before, 3)
  assert.equal(after[0], 3)
  assert.deepEqual([...after].sort(), [0, 1, 2, 3, 4])
  for (let s = 0; s < 5; s++) assert.notEqual(after.indexOf(s), before.indexOf(s), `scene ${s} stayed put`)
})

test('picking the one in focus changes nothing; an unknown scene neither', () => {
  const o = [2, 0, 1, 4, 3]
  assert.equal(bringForward(o, 2), o)
  assert.equal(bringForward(o, 9), o)
})

test('one slot in focus, in front, and the biggest', () => {
  assert.equal(SLOTS[0].s, 1)
  assert.ok(SLOTS.slice(1).every((s) => s.s < 1 && s.z < SLOTS[0].z))
})

test('the lean is -1..1 and 0 in the middle', () => {
  const box = { left: 100, top: 50, width: 400, height: 200 }
  assert.deepEqual(lean(300, 150, box), [0, 0])
  assert.deepEqual(lean(100, 50, box), [-1, -1])
  assert.deepEqual(lean(5000, -5000, box), [1, -1])
  assert.deepEqual(lean(1, 1, { left: 0, top: 0, width: 0, height: 0 }), [0, 0])
})
