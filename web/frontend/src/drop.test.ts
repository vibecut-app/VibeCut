import assert from 'node:assert/strict'
import { test } from 'node:test'
import { dropLiveStills, type Picked } from './drop.ts'

const f = (relpath: string): Picked => ({ file: { name: relpath.split('/').pop()! } as File, relpath })

test('photos are clips too, but a Live Photo comes once, as its video', () => {
  const got = dropLiveStills([f('trip/IMG_1.HEIC'), f('trip/IMG_1.MOV'), f('trip/IMG_2.jpg'), f('trip/IMG_3.mp4'), f('other/IMG_1.png')])
  assert.deepEqual(got.map((p) => p.relpath), ['trip/IMG_1.MOV', 'trip/IMG_2.jpg', 'trip/IMG_3.mp4', 'other/IMG_1.png'])
})
