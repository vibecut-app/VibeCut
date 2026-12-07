// Watch it edit (makeShow.ts): a clip carried from Media onto the timeline,
// the way an editor drags one in (sarah, 2026-12-03: "they're dragged in from
// the files folder ... each frame is popped in the time line one by one").
// A copy of the clip's tile flies from its place in Media to where the shot
// has just landed on the timeline, then goes. Purely a picture: the board is
// already the step's own; nothing here changes the edit.

/** The clip a timeline key belongs to: "clip:3", "clip:3~1200" → "clip". */
export function clipOfKey(key: string): string {
  return key.split('~')[0].split(':')[0]
}

const FLY_MS = 420

export function flyClip(key: string, ms = FLY_MS): void {
  if (typeof document === 'undefined' || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return
  const esc = (x: string) => (typeof CSS !== 'undefined' && typeof CSS.escape === 'function' ? CSS.escape(x) : x.replace(/"/g, '\\"'))
  const from = document.querySelector<HTMLElement>(`[data-clip="${esc(clipOfKey(key))}"]`)
  const to = document.querySelector<HTMLElement>(`[data-key="${esc(key)}"]`)
  if (!from || !to) return
  const a = from.getBoundingClientRect()
  const b = to.getBoundingClientRect()
  if (!a.width || !b.width) return
  const img = from.querySelector('img')
  const ghost = document.createElement('div')
  Object.assign(ghost.style, {
    position: 'fixed', left: `${a.left}px`, top: `${a.top}px`, width: `${a.width}px`, height: `${a.height}px`,
    zIndex: '70', pointerEvents: 'none', borderRadius: '8px', overflow: 'hidden',
    boxShadow: '0 8px 24px rgba(0,0,0,0.5)', outline: '2px solid #C7B5FF',
    backgroundImage: img ? `url("${img.currentSrc || img.src}")` : '', backgroundSize: 'cover', backgroundPosition: 'center',
  })
  document.body.appendChild(ghost)
  const dx = b.left - a.left
  const dy = b.top - a.top
  const sx = b.width / a.width
  const sy = b.height / a.height
  const anim = ghost.animate([
    { transform: 'translate(0,0) scale(1)', opacity: 1 },
    { transform: `translate(${dx * 0.5}px, ${dy * 0.5 - 40}px) scale(${(1 + sx) / 2}, ${(1 + sy) / 2})`, opacity: 1, offset: 0.55 },
    { transform: `translate(${dx}px, ${dy}px) scale(${sx}, ${sy})`, opacity: 0.2 },
  ], { duration: ms, easing: 'cubic-bezier(.3,.7,.3,1)', fill: 'forwards' })
  ghost.style.transformOrigin = '0 0'
  const done = () => ghost.remove()
  anim.onfinish = done
  window.setTimeout(done, ms + 200)
}
