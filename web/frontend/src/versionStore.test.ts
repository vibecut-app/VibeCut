import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { ProjectMeta } from './types.ts'
import { families, otherFrame, versionHandOff } from './versionStore.ts'

const row = (id: string, more: Partial<ProjectMeta>): ProjectMeta => ({
  id, name: 'A day', created: 0, updated: 0, clips: 3, duration: 30, cover: null, stage: 'story', edits: 0, exports: 0,
  board: null, last_export: null, ...more,
})

test('a family is one card: its main version on top, its versions inside with the Original first', () => {
  // as Home gets them: newest first
  const list = [
    row('c', { family: 'a', version: 'Short', created: 3, original: false, main: true }),
    row('x', { family: 'x', version: 'Original', created: 2, original: true, main: true, name: 'Another video' }),
    row('b', { family: 'a', version: 'Wide', created: 2, original: false, main: false }),
    row('a', { family: 'a', version: 'Original', created: 1, original: true, main: false }),
  ]
  const cards = families(list)
  assert.equal(cards.length, 2)
  assert.equal(cards[0].main.id, 'c')
  assert.deepEqual(cards[0].versions.map((v) => v.id), ['a', 'b', 'c'])
  assert.deepEqual(cards[1].versions.map((v) => v.id), ['x'])
})

test('control: videos with no family stay one card each', () => {
  const cards = families([row('p', {}), row('q', {})])
  assert.deepEqual(cards.map((c) => [c.main.id, c.versions.length]), [['p', 1], ['q', 1]])
})

test('the other frame: upright goes wide, wide goes upright (a short while it is short enough)', () => {
  assert.equal(otherFrame('short', 40), 'wide')
  assert.equal(otherFrame('tall', 300), 'wide')
  assert.equal(otherFrame('wide', 40), 'short')
  assert.equal(otherFrame('wide', 300), 'tall')
})

test('what waits for a version is handed over once, and only to that version', () => {
  versionHandOff.set('aaa', { t: 4.2, play: true })
  assert.equal(versionHandOff.take('bbb'), null)
  assert.deepEqual(versionHandOff.take('aaa'), { t: 4.2, play: true })
  assert.equal(versionHandOff.take('aaa'), null)
})
