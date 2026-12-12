import { test } from 'node:test'
import assert from 'node:assert/strict'
import { FLOOR_DB, level, wavePath, wavesKey } from './waves.ts'

test('a full-scale peak fills the box, silence and mute draw nothing', () => {
  assert.equal(level(255), 1)
  assert.equal(level(0), 0)
  assert.equal(level(200, 0), 0)
})

test('decibels: a sound 24 dB down is half as tall, the floor is flat', () => {
  const half = 255 * 10 ** (-(FLOOR_DB / 2) / 20)
  assert.ok(Math.abs(level(half) - 0.5) < 0.01)
  assert.equal(level(255 * 10 ** (-(FLOOR_DB + 3) / 20)), 0)
})

test('the volume slider moves the wave: 50% is 6 dB lower', () => {
  const d = level(128) - level(128, 0.5)
  assert.ok(Math.abs(d - 20 * Math.log10(2) / FLOOR_DB) < 1e-6)
})

test('the path is mirrored about its middle, or stands on the bottom', () => {
  const p = wavePath([255, 0])
  assert.ok(p.startsWith('M0,50 L0,0.0 1,0.0 1,50.0 2,50.0'))
  assert.ok(p.includes('1,100.0 0,100.0'))
  const s = wavePath([255], 1, 100)
  assert.ok(s.includes('0,0.0 1,0.0') && !s.includes('-'))
  assert.equal(wavePath([]), '')
})

test('the key changes when a shot is trimmed, not when nothing moved', () => {
  const tl = { total: 4, items: [{ key: 'a', src_start: 0, src_end: 2, seq_start: 0, seq_end: 2 }] }
  const k = wavesKey(tl, 'm')
  assert.equal(wavesKey({ ...tl }, 'm'), k)
  assert.notEqual(wavesKey({ ...tl, items: [{ ...tl.items[0], src_start: 0.5 }] }, 'm'), k)
  assert.notEqual(wavesKey(tl, 'other song'), k)
})
