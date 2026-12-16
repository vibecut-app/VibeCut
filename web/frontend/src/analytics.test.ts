import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ALLOWED, clean } from './analytics.ts'

test('only what the table lists leaves the page', () => {
  assert.deepEqual(clean('home_viewed', { films: 3, sample_ready: true, signed_in: false, name: 'Sarah', file: 'IMG_4492.MOV' }),
                   { films: 3, sample_ready: true, signed_in: false })
})

test('a sentence, a path or a file name is never a value', () => {
  assert.deepEqual(clean('start_chosen', { way: 'my clips from Lisbon' }), {})
  assert.deepEqual(clean('start_chosen', { way: '/Users/someone/Movies/day.mov' }), {})
  assert.deepEqual(clean('action_failed', { what: 'IMG 4492.MOV', status: 500 }), { status: 500 })
  assert.deepEqual(clean('start_chosen', { way: 'sample' }), { way: 'sample' })
})

test('not a number is not sent as one', () => {
  assert.deepEqual(clean('home_viewed', { films: NaN, sample_ready: 'yes please' }), {})
})

test('no event carries free text', () => {
  for (const props of Object.values(ALLOWED))
    for (const p of props) assert.ok(!/note|text|name|file|path|prompt|words|title/.test(p), p)
})
