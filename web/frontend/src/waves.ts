// Sound waves on the timeline: how loud a shot's own sound, a sound strip
// or the music is, moment by moment (backend peaks.py, GET /api/peaks).
// Drawn on a decibel scale as iMovie and Premiere do, so a quiet room is
// still visible and a shout doesn't flatten everything else; scaled by the
// volume the creator set, and flat when muted.

/** what /api/peaks returns: 0-255 peaks per 1/per_s s of edit time */
export interface Peaks {
  per_s: number
  shots: Record<string, number[]>
  strips: Record<string, number[]>
  voice: Record<string, number[]>
  music: number[] | null
}

/** the quietest sound drawn, in dB under full scale: anything under it is a flat line */
export const FLOOR_DB = 48

/** a peak (0-255) at a volume (1 = as filmed) as a height 0..1 */
export function level(peak: number, gain = 1): number {
  if (peak <= 0 || gain <= 0) return 0
  const db = 20 * Math.log10((peak / 255) * gain)
  return Math.max(0, Math.min(1, (db + FLOOR_DB) / FLOOR_DB))
}

/** an SVG path for peaks drawn in a box n wide and 100 high, mirrored about
 *  `mid` (50 = the middle; 100 = standing on the bottom edge) */
export function wavePath(peaks: number[], gain = 1, mid = 50): string {
  const n = peaks.length
  if (!n) return ''
  const reach = mid >= 100 ? 100 : Math.min(mid, 100 - mid)
  const top: string[] = [], bottom: string[] = []
  for (let i = 0; i < n; i++) {
    const h = level(peaks[i], gain) * reach
    top.push(`${i},${(mid - h).toFixed(1)} ${i + 1},${(mid - h).toFixed(1)}`)
    bottom.push(`${i + 1},${Math.min(100, mid + (mid >= 100 ? 0 : h)).toFixed(1)} ${i},${Math.min(100, mid + (mid >= 100 ? 0 : h)).toFixed(1)}`)
  }
  return `M0,${mid} L${top.join(' ')} L${n},${mid} L${bottom.reverse().join(' ')} Z`
}

/** what the waves depend on: refetch only when one of these changes */
export function wavesKey(tl: { items: { key: string; src_start: number; src_end: number; seq_start: number; seq_end: number }[]; total: number;
  audio?: { strips?: { id: string; at: number; dur: number }[]; voice?: { id: string; dur: number }[] } }, music: string | null): string {
  return JSON.stringify([tl.total, music, tl.items.map((i) => [i.key, i.src_start, i.src_end, i.seq_end - i.seq_start]),
    (tl.audio?.strips ?? []).map((s) => [s.id, s.dur]), (tl.audio?.voice ?? []).map((v) => [v.id, v.dur])])
}
