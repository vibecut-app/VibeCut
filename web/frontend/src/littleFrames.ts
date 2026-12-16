// The little frames on Home for someone signed out (sarah, 2026-12-12):
// where each frame sits, and how they move round when one is picked.
// Pure, so the order can be tested without a browser.

/** A place on the field, from its middle: offset in px, size, how far it
 *  follows the cursor (depth) and which is in front. Slot 0 is the one in focus. */
export type Slot = { x: number; y: number; s: number; d: number; z: number }

export const SLOTS: Slot[] = [
  { x: 0, y: 0, s: 1, d: 14, z: 5 },
  { x: -162, y: -128, s: 0.56, d: 6, z: 2 },
  { x: 160, y: -122, s: 0.52, d: 5, z: 1 },
  { x: -164, y: 132, s: 0.5, d: 7, z: 3 },
  { x: 158, y: 138, s: 0.6, d: 9, z: 4 },
]

/** order[slot] = scene. Picking a scene brings it into focus and moves every
 *  other frame on by one place, so the whole field rearranges, not two frames. */
export function bringForward(order: number[], scene: number): number[] {
  if (order[0] === scene || !order.includes(scene)) return order
  const rest = order.filter((x) => x !== scene)
  const turned = (r: number) => [scene, ...rest.slice(r), ...rest.slice(0, r)]
  for (let r = 0; r < rest.length; r++) {
    const o = turned(r)
    if (o.every((x, i) => order[i] !== x)) return o
  }
  return turned(1)
}

/** The cursor as -1..1 across a box, held inside it: what the frames lean by. */
export function lean(px: number, py: number, box: { left: number; top: number; width: number; height: number }): [number, number] {
  const c = (v: number) => Math.max(-1, Math.min(1, v))
  if (!box.width || !box.height) return [0, 0]
  return [c(((px - box.left) / box.width) * 2 - 1), c(((py - box.top) / box.height) * 2 - 1)]
}
