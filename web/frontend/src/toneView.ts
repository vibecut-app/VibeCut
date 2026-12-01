// A shot matched to the rest of its scene (backend match.py). One transfer,
// out = gain * in ** p per channel, drawn here as an SVG filter and by the
// export as ffmpeg's lutrgb with the same numbers, so the player shows what
// the file will have.

export type Tone = { p: number; r: number; b: number }

/** The filter's id for a tone: the same numbers give the same filter. */
export const toneId = (t: Tone) => `vct-${Math.round(t.p * 1000)}-${Math.round(t.r * 1000)}-${Math.round(t.b * 1000)}`

/** For a CSS `filter`: the tone's filter, or nothing for a shot as filmed. */
export const toneCss = (t: Tone | null | undefined) => (t ? `url(#${toneId(t)})` : '')

/** The distinct tones among some items, for the defs to draw once each. */
export function tonesOf(items: { tone?: Tone | null }[]): Tone[] {
  const seen = new Map<string, Tone>()
  for (const it of items) if (it.tone) seen.set(toneId(it.tone), it.tone)
  return [...seen.values()]
}

/** What the transfer does to one 0..1 channel value (tests, and nothing else). */
export const toneAt = (t: Tone, v: number, c: 'r' | 'g' | 'b') =>
  Math.min(1, Math.max(0, (c === 'g' ? 1 : t[c]) * Math.pow(Math.min(1, Math.max(0, v)), t.p)))

// A mood (backend moods.py): the video's one look leaned for the whole video,
// a part or a shot. One more transfer after the match and before the look:
//   v = clip(gain * in ** p);  v = clip((v - 0.5) * k + 0.5);  out = saturate(v, s)
// with SVG's own saturate weights, so the export's colorchannelmixer agrees.

export type Mood = { p: number; r: number; b: number; k: number; s: number }
const LUMA = [0.213, 0.715, 0.072] as const

export const moodId = (m: Mood) => `vcm-${[m.p, m.r, m.b, m.k, m.s].map((x) => Math.round(x * 1000)).join('-')}`
export const moodCss = (m: Mood | null | undefined) => (m ? `url(#${moodId(m)})` : '')

export function moodsOf(items: { mood?: Mood | null }[]): Mood[] {
  const seen = new Map<string, Mood>()
  for (const it of items) if (it.mood) seen.set(moodId(it.mood), it.mood)
  return [...seen.values()]
}

const clip = (v: number) => Math.min(1, Math.max(0, v))

/** What the mood does to one pixel (0..1 each): the backend's formula, for tests. */
export function moodAt(m: Mood, rgb: [number, number, number]): [number, number, number] {
  const g = [m.r, 1, m.b]
  const v = rgb.map((x, i) => clip((clip(g[i] * Math.pow(clip(x), m.p)) - 0.5) * m.k + 0.5))
  const out = [0, 1, 2].map((i) => clip([0, 1, 2].reduce((sum, j) => sum + ((i === j ? LUMA[j] + (1 - LUMA[j]) * m.s : LUMA[j] - LUMA[j] * m.s) * v[j]), 0)))
  return out as [number, number, number]
}

/** The mood's numbers from its steps: the backend's `moods.numbers`, so a lean shows the moment it is tapped. */
export const MOOD_STEP = { warm: 0.035, light: 0.075, k: 0.07, s: 0.08 }
