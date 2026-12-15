import assert from 'node:assert/strict'
import { test } from 'node:test'
import { foundLine, MAKING, musicIsSlow, POST_ANSWERS, QUICK, STEP_WORDS, watchedEnough } from './firstRun.ts'

test('a finished step says only what the server reported', () => {
  assert.equal(foundLine('choosing', { moments: 14, clips: 9 }), '14 moments from 9 clips')
  assert.equal(foundLine('choosing', { moments: 1, clips: 1 }), '1 moment from 1 clip')
  assert.equal(foundLine('music', { song: 'Brighter Folk' }), '\u201cBrighter Folk\u201d')
  assert.equal(foundLine('music', { song: '' }), 'none this time')
  assert.equal(foundLine('words', { captions: 0 }), 'no captions')
  assert.equal(foundLine('words', { captions: 5 }), '5 captions')
})

test('nothing reported, nothing said', () => {
  assert.equal(foundLine('choosing', undefined), '')
  assert.equal(foundLine('choosing', {}), '')
  assert.equal(foundLine('music', { moments: 3 }), '')
  assert.equal(foundLine('landing', { moments: 3, song: 'x', captions: 2 }), '')
})

test('the six answers, in the order asked for', () => {
  assert.deepEqual(MAKING.map((m) => m.label), ['A day in my life', 'Travel diary', 'Cinematic recap', 'Talking vlog', 'Instagram Reel', 'Surprise me'])
  assert.deepEqual(MAKING.map((m) => m.id), ['day', 'travel', 'cinematic', 'talking', 'reel', 'surprise'])
})

test('the eight quick edits and the three answers', () => {
  assert.deepEqual(QUICK.map((q) => q.label), ['Too slow', 'Too chaotic', 'Feels like a slideshow', 'More personality', 'More talking', 'Less text',
                                              'Change the music', 'Try another direction'])
  assert.deepEqual(POST_ANSWERS.map((a) => a.label), ['Yes, right now', 'With a few changes', 'Probably not'])
})

test('every step a Make can stop in has words', () => {
  for (const s of ['queued', 'choosing', 'music', 'words', 'checking', 'landing']) assert.ok(STEP_WORDS[s], s)
})

test('the question waits until the video has really played', () => {
  assert.equal(watchedEnough(0, 40), false)
  assert.equal(watchedEnough(7.5, 40), false)
  assert.equal(watchedEnough(8, 40), true)
  assert.equal(watchedEnough(3, 5), true)      // a 5 s video: most of it
  assert.equal(watchedEnough(2, 5), false)
  assert.equal(watchedEnough(100, 0), false)   // nothing to watch
})

test('the video without music is offered only once the song search has run a while', () => {
  assert.equal(musicIsSlow('music', 2, 5), false)
  assert.equal(musicIsSlow('music', 2, 10), true)
  assert.equal(musicIsSlow('choosing', 2, 60), false)
  assert.equal(musicIsSlow('music', null, 60), false)
})
