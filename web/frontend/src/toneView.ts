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
