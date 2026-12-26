import { useEffect, useRef, useState, type RefObject } from 'react'
import type { Segment } from '../types'
import { dur } from '../format'
import { hideStill, settleStill, swapSource } from '../hold'
import { OverlayCanvas, type OverlayEdit, type OverlayView } from './OverlayCanvas'
import { FxDefs } from './Effects'
import { phStore, transportStore, useStore } from '../transport'
import { baseRect, movedBy, placedBox, placeLine, settled, sizedBy, type Place } from '../placeView'

/** The clicked shot's picture, to move and size on the preview by hand. */
export type PlaceEdit = {
  n: number
  transform: Place | null
  rotate: number
  fill: boolean
  /** the shot's seconds in the edit: the handles show while the playhead is on it */
  from: number
  to: number
  onLive: (t: Place | null) => void
  onCommit: (t: Place | null, label: string) => Promise<boolean>
}
type PlaceDrag = { mode: 'move' | 'size'; x0: number; y0: number; d0: number; start: Place | null; moved: boolean; last: Place | null }

// One <video> element. Two drivers share it: a preview (a span or a queue
// of spans from the shelf or a storyboard card, via `segment`) and the
// timeline transport, which drives the element directly through `videoRef`.
// With no segment, this component leaves the element alone.
//
// When the transport drives it, the picture sits in a stage with the
// export's shape (scaled to fit and padded, as the export does) and the
// words on screen are drawn over it -- so the preview is the export.
export function Player({ videoRef, backRef, veilRef, bars, segment, label, gap, onTime, onEnd, onPlayingChange, overlay, frame, overlayEdit, dark, controls, onVideo, place }: {
  videoRef: RefObject<HTMLVideoElement | null>
  // the next shot, waiting (transport.ts), and the dip/flash veil -- the join as the export renders it
  backRef?: RefObject<HTMLVideoElement | null>
  veilRef?: RefObject<HTMLDivElement | null>
  bars?: number                    // cinematic bars, each as a share of the frame's height
  segment: Segment | null
  label: string
  gap: boolean
  onTime: (t: number) => void
  onEnd: () => void
  onPlayingChange: (playing: boolean) => void
  overlay?: OverlayView | null
  overlayEdit?: OverlayEdit
  frame?: { w: number; h: number } | null
  /** the edit screen: the picture on black, with `controls` under it instead of the label */
  dark?: boolean
  controls?: React.ReactNode
  /** controls laid over the picture itself (the Watch view: play, scrub, full screen on hover) */
  onVideo?: React.ReactNode
  place?: PlaceEdit | null
}) {
  const seg = useRef<Segment | null>(null)
  const box = useRef<HTMLDivElement>(null)
  const [room, setRoom] = useState({ w: 0, h: 0 })

  useEffect(() => {
    const el = box.current
    if (!el) return
    const ro = new ResizeObserver(() => setRoom({ w: el.clientWidth, h: el.clientHeight }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  useEffect(() => {
    const el = videoRef.current
    seg.current = segment
    if (!el || !segment) return
    const src = `/api/video/${segment.clipId}`
    hideStill()
    const go = () => {
      if (seg.current !== segment) return // another preview took over while this one loaded
      el.currentTime = segment.start
      // A paused element after the seek is what showed black (sarah, 2026-10-14,
      // a left-out clip in Frames): if Safari won't start it with sound once the
      // click is long past, start it muted rather than leave nothing playing,
      // and keep the decoded frame up either way.
      if (segment.autoplay) {
        el.play().catch(() => {
          el.muted = true
          el.play().catch(() => settleStill(el))
        })
      } else settleStill(el)
    }
    // Seek once a frame has arrived, not just the metadata: Safari paints
    // black for a seek made before any frame data is in (transport.ts does the same).
    if (el.getAttribute('src') !== src) {
      el.addEventListener('loadeddata', go, { once: true })
      swapSource(el, src)
    } else if (el.readyState >= 2) {
      go()
    } else {
      el.addEventListener('loadeddata', go, { once: true })
    }
  }, [segment, videoRef])

  // The stage: the export's aspect, fitted into the room.
  const staged = !segment && !!frame && room.w > 0
  let stage = { left: 0, top: 0, w: room.w, h: room.h }
  if (staged) {
    const s = Math.min(room.w / frame!.w, room.h / frame!.h)
    const w = frame!.w * s
    const h = frame!.h * s
    stage = { left: (room.w - w) / 2, top: (room.h - h) / 2, w, h }
  }

  // Her hands on the clicked shot's picture (CapCut's Transform): drag it to
  // move it, drag a corner to make it bigger or smaller; one turn when let go.
  const ph = useStore(phStore)
  const tr = useStore(transportStore)
  const [, setLoaded] = useState(0)
  const [live, setLive] = useState<Place | null | undefined>(undefined)
  const pdrag = useRef<PlaceDrag | null>(null)
  const placeKey = JSON.stringify(place?.transform ?? null) + (place?.n ?? '')
  useEffect(() => { setLive(undefined) }, [placeKey])
  const handles = staged && !!place && !segment && !gap && !tr.playing && ph >= place.from - 1e-3 && ph < place.to - 1e-3
  const vid = videoRef.current
  const base = baseRect(stage.w, stage.h, vid?.videoWidth ?? 0, vid?.videoHeight ?? 0, place?.rotate ?? 0, place?.fill ?? false)
  const cur = live !== undefined ? live : place?.transform ?? null
  const pb = placedBox(stage.w, stage.h, base, cur)
  const at = (e: { clientX: number; clientY: number }) => {
    const r = box.current!.getBoundingClientRect()
    return { x: e.clientX - r.left - stage.left, y: e.clientY - r.top - stage.top }
  }
  const placeDown = (e: React.PointerEvent, mode: 'move' | 'size') => {
    if (!handles || !place || e.button !== 0) return
    const p = at(e)
    if (mode === 'move') {
      // only on the picture itself (its box, turned back by its angle)
      const a = -pb.angle * Math.PI / 180, dx = p.x - pb.cx, dy = p.y - pb.cy
      const u = dx * Math.cos(a) - dy * Math.sin(a), w = dx * Math.sin(a) + dy * Math.cos(a)
      if (Math.abs(u) > pb.w / 2 || Math.abs(w) > pb.h / 2) return
    }
    e.stopPropagation()
    e.preventDefault()
    pdrag.current = { mode, x0: p.x, y0: p.y, d0: Math.hypot(p.x - pb.cx, p.y - pb.cy), start: cur, moved: false, last: cur }
    // the window follows the hand until it lets go (a capture on the stage was dropped mid-drag)
    const mv = (ev: PointerEvent) => moveRef.current(ev)
    const up = () => { window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up); upRef.current() }
    window.addEventListener('pointermove', mv)
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', up)
  }
  const placeMove = (e: { clientX: number; clientY: number }) => {
    const d = pdrag.current
    if (!d || !place) return
    const p = at(e)
    if (!d.moved && Math.hypot(p.x - d.x0, p.y - d.y0) < 3) return
    d.moved = true
    const c = placedBox(stage.w, stage.h, base, d.start)
    const next = settled(d.mode === 'move'
      ? movedBy(d.start, p.x - d.x0, p.y - d.y0, stage.w, stage.h)
      : sizedBy(d.start, d.d0, Math.hypot(p.x - c.cx, p.y - c.cy)))
    d.last = next
    setLive(next)
    place.onLive(next)
  }
  const placeUp = async () => {
    const d = pdrag.current
    pdrag.current = null
    if (!d?.moved || !place) return
    if (JSON.stringify(d.last) === JSON.stringify(place.transform ?? null)) return
    if (!(await place.onCommit(d.last, placeLine(place.n, place.transform, d.last)))) {
      setLive(undefined)
      place.onLive(place.transform)
    }
  }

  const moveRef = useRef(placeMove)
  const upRef = useRef(placeUp)
  moveRef.current = placeMove
  upRef.current = placeUp

  return (
    <div className={`flex min-h-0 flex-1 flex-col ${dark ? 'bg-canvas' : 'bg-raised'}`}>
      <div ref={box} className={`group/vid relative min-h-0 flex-1 ${dark ? 'm-4 mb-2' : ''}`}
           onPointerDown={handles ? (e) => placeDown(e, 'move') : undefined}>
        <div className="absolute overflow-hidden bg-black" style={staged
          ? { left: stage.left, top: stage.top, width: stage.w, height: stage.h }
          : { inset: 0 }}>
          {/* the blur behind a whole picture where filling the frame would cut a face (transport.paint) */}
          <canvas data-backdrop className="pointer-events-none absolute inset-0 size-full" style={{ zIndex: 0, visibility: 'hidden' }} />
          <video
            ref={videoRef}
            className={`absolute inset-0 size-full object-contain ${gap ? 'invisible' : ''}`}
            playsInline preload="auto"
            onLoadedData={() => setLoaded((n) => n + 1)}
            onTimeUpdate={(e) => {
              const s = seg.current
              if (!s) return
              const t = e.currentTarget.currentTime
              onTime(Math.max(0, t - s.start))
              if (t >= s.end - 0.04) {
                e.currentTarget.pause()
                onEnd()
              }
            }}
            onPlay={() => onPlayingChange(true)}
            onPause={() => onPlayingChange(false)}
          />
          {backRef && <video ref={backRef} muted playsInline aria-hidden
                             className={`pointer-events-none absolute inset-0 size-full object-contain ${gap ? 'invisible' : ''}`}
                             style={{ opacity: 0 }} />}
          {/* each shot's effect: what lies over the picture (flashes, corners, scanlines, grain; transport.paint) */}
          {veilRef && <>
            <FxDefs id="vcfx" />
            <div data-fx-tint className={`pointer-events-none absolute inset-0 z-[3] ${segment ? 'invisible' : ''}`} />
            <div data-fx-grain className={`pointer-events-none absolute inset-0 z-[3] mix-blend-overlay ${segment ? 'invisible' : ''}`} style={{ opacity: 0 }} />
          </>}
          {/* The edit's dips and flashes; never over a clip previewed from the shelf
              (at a fade from black it covered the whole preview: sarah, 2026-10-14). */}
          {veilRef && <div ref={veilRef} className={`pointer-events-none absolute inset-0 z-[3] ${segment ? 'invisible' : ''}`} style={{ opacity: 0, background: 'black' }} />}
          {staged && !!bars && <>
            <div className="pointer-events-none absolute inset-x-0 top-0 z-[3] bg-black" style={{ height: `${bars * 100}%` }} />
            <div className="pointer-events-none absolute inset-x-0 bottom-0 z-[3] bg-black" style={{ height: `${bars * 100}%` }} />
          </>}
          {/* the last frame, held while the next clip loads (hold.ts) */}
          <canvas data-hold className={`pointer-events-none absolute inset-0 z-[4] size-full object-contain ${gap ? 'hidden' : ''}`} style={{ visibility: 'hidden' }} />
          {gap && <div className="absolute inset-0 grid place-items-center text-[12px] text-zinc-700">gap</div>}
          {staged && overlay && (overlay.items.length > 0 || !!overlay.graphics?.length) && <OverlayCanvas view={overlay} width={stage.w} height={stage.h} edit={overlayEdit} />}
        </div>
        {onVideo && (
          <div className="pointer-events-none absolute z-[6]" style={staged ? { left: stage.left, top: stage.top, width: stage.w, height: stage.h } : { inset: 0 }}>
            {onVideo}
          </div>
        )}
        {handles && base.w > 0 && (
          <div data-place className="pointer-events-none absolute z-[7] outline outline-1 outline-accent/80"
               style={{ left: stage.left + pb.cx - pb.w / 2, top: stage.top + pb.cy - pb.h / 2, width: pb.w, height: pb.h,
                        transform: pb.angle ? `rotate(${pb.angle}deg)` : undefined, cursor: 'move' }}>
            {([['-left-1.5 -top-1.5', 'nwse-resize'], ['-right-1.5 -top-1.5', 'nesw-resize'],
               ['-bottom-1.5 -left-1.5', 'nesw-resize'], ['-bottom-1.5 -right-1.5', 'nwse-resize']] as const).map(([c, cursor]) => (
              <i key={c} data-place-corner aria-label="Drag to make the picture bigger or smaller"
                 className={`pointer-events-auto absolute block size-3 rounded-sm border border-accent bg-zinc-900 ${c}`}
                 style={{ cursor }} onPointerDown={(e) => placeDown(e, 'size')} />
            ))}
            {live !== undefined && pdrag.current && (
              <span className="mono absolute left-1/2 top-2 -translate-x-1/2 rounded bg-zinc-900/90 px-2 py-0.5 text-[13px] text-zinc-100">
                {Math.round(((live?.scale) ?? 1) * 100)}%
              </span>
            )}
          </div>
        )}
      </div>
      {controls ?? (
        <div className="flex h-7 shrink-0 items-center justify-between border-t border-line bg-panel px-3 text-[12px] text-muted">
          <span className="truncate">{label}</span>
          {segment && <span className="tabular-nums">{dur(segment.end - segment.start)}</span>}
        </div>
      )}
    </div>
  )
}
