// A shot's picture moved and sized by hand on the preview (CapCut's
// Transform handles; sarah, 2026-12-13: "why cant i adjust expanding or
// shrinking the frame of the video?"). The numbers are the board's
// `transform` that export._placed draws: the centre moved by shares of the
// frame, the size about the picture's own centre, a free angle.

export type Place = { x?: number; y?: number; scale?: number; angle?: number }

export const SCALE_MIN = 0.1
export const SCALE_MAX = 4
/** pulls onto the middle lines, and onto its own size, within this share */
export const SNAP = 0.02

/** The picture as shown before her transform: the frame when it fills it,
 *  else the picture fitted inside it (quarter turns swap its sides). */
export function baseRect(W: number, H: number, vw: number, vh: number, rotate = 0, fill = false) {
  if (fill || !vw || !vh) return { w: W, h: H }
  const [pw, ph] = rotate % 180 ? [vh, vw] : [vw, vh]
  const k = Math.min(W / pw, H / ph)
  return { w: pw * k, h: ph * k }
}

/** Where the handles' box sits on a W x H stage: its centre, size and angle. */
export function placedBox(W: number, H: number, base: { w: number; h: number }, t: Place | null | undefined) {
  const k = t?.scale ?? 1
  return { cx: W / 2 + (t?.x ?? 0) * W, cy: H / 2 + (t?.y ?? 0) * H, w: base.w * k, h: base.h * k, angle: t?.angle ?? 0 }
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const r4 = (v: number) => Math.round(v * 1e4) / 1e4

/** The picture dragged by (dx, dy) pixels from where it was. */
export function movedBy(t: Place | null | undefined, dx: number, dy: number, W: number, H: number): Place {
  let x = (t?.x ?? 0) + dx / W, y = (t?.y ?? 0) + dy / H
  if (Math.abs(x) < SNAP) x = 0
  if (Math.abs(y) < SNAP) y = 0
  return { ...(t ?? {}), x: r4(clamp(x, -1, 1)), y: r4(clamp(y, -1, 1)) }
}

/** A corner dragged: the size grows with the corner's distance from the
 *  picture's centre (d0 at the start, d now), as a pinch does. */
export function sizedBy(t: Place | null | undefined, d0: number, d: number): Place {
  let k = (t?.scale ?? 1) * (d / Math.max(4, d0))
  if (Math.abs(k - 1) < SNAP) k = 1
  return { ...(t ?? {}), scale: r4(clamp(k, SCALE_MIN, SCALE_MAX)) }
}

/** The same place, or nothing at all once it is the picture as filmed. */
export function settled(t: Place): Place | null {
  const plain = !(t.x ?? 0) && !(t.y ?? 0) && (t.scale ?? 1) === 1 && !(t.angle ?? 0)
  return plain ? null : t
}

/** How a hand change reads in History. */
export function placeLine(n: number, before: Place | null | undefined, after: Place | null): string {
  if (!after) return `Shot ${n}'s picture is back in the middle, at its own size`
  const k0 = before?.scale ?? 1, k1 = after.scale ?? 1
  if (Math.abs(k1 - k0) > 1e-6) return `Shot ${n} at ${Math.round(k1 * 100)}% of its size`
  return `You moved shot ${n}'s picture on the preview`
}
