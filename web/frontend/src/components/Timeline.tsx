import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { clock, locate, parseTimecode, readout, smpte, type SeqItem } from '../sequence'
import { approaching, DEFAULT_THRESHOLD_PX, snap, type Target, type TargetType } from '../snap'
import { phStore, snapStore, transport, transportStore, useStore } from '../transport'
import type { Graphic, JoinInfo, Overlay, SoundStrip, TimelineData } from '../types'
import { KIND_META } from '../overlayDraw'
import { pieceName } from '../graphicDraw'
import { SHOT_MIME } from './Shelf'
import { Icon, type IconName } from './icons'
import type { ShowTool } from '../makeShow'
import { Brackets } from '../ui'
import { api } from '../api'
import { wavePath, wavesKey, type Peaks } from '../waves'
import { LABEL_GAP_PX, rulerFps, rulerLabel, rulerMarks, rulerScale, TICK_GAP_PX } from '../ruler'
import { anchoredScroll, clampZoom, fromSlider, maxZoom, toSlider, wheelFactor } from '../zoom'

const TL_MIME = 'application/x-vibecut-tl'
const MIN_W = 56
const GAP = 2
const PAD = 12

export const TICK: Record<TargetType, string> = {
  shot: '#44403c', silence: '#059669', motion: '#d97706', beat: '#1f5f8b', word: '#7c3aed', marker: '#b8cde2',
}
const TICK_H: Record<TargetType, number> = { shot: 14, silence: 9, motion: 7, beat: 6, word: 8, marker: 0 }
const MARK_CLS = { added: 'bg-emerald-400', moved: 'bg-amber-300', trimmed: 'bg-sky-400' } as const
// A stretch of the edit: marked with I and O, or dragged along the ruler with Shift held (`drag`: then a
// plain click on the ruler lets it go; marks set by key stay while the playhead is moved between them).
export type Marks = { in: number | null; out: number | null; drag?: boolean }

const LANE_ROW = 20
const SOUND_H = 26   // a row of the Audio lane: sound taken off shots, the music
// The lanes, top to bottom: the ruler, the parts' names, the picture (Video),
// the captions, then the sound (Audio) -- as in her reference picture
// (sarah, 2026-10-16), each named in a column on the left.
const VIDEO_TOP = 48
// The picture never gets squeezed out: with many caption rows in a short
// panel the lanes scroll up and down instead (sarah, 2026-10-18: "where are
// my frames" -- three caption rows had left the Video row 0 px tall).
const MIN_VIDEO_H = 56
const LANE_GAP = 6
const LABEL_W = 96
// A caption being dragged: where it started, where it is, the line it's
// stuck to, and whether it's been let go and waits for the edit to come back.
type Drag = { id: string; mode: 'move' | 'start' | 'end'; x0: number; start0: number; end0: number; start: number; end: number
  moved: boolean; guide: number | null; pending: boolean }
const MIN_CAPTION_S = 0.5
// a graphic animation's pill, beside the captions' own colours
const ART = { icon: '✦', color: '#f9c5de' }

/** How much longer (source seconds) a shot gets with one end dragged to `to`.
 *  `edge` is the end that plays first ('in') or last; backwards, the first to
 *  play is the source's end (board.trim). */
function growOf(it: SeqItem, ed: { edge: 'in' | 'out'; to: number }): number {
  const first = ed.edge === 'in'
  return first !== !!it.reverse ? it.src_start - ed.to : ed.to - it.src_end
}

export function Timeline({ tl, marks, marksOf, selected, selectedMany = [], flash, alt, snapOff = false, onSnapToggle, onMarker, onMarkerEdit, onSelect, onReorder,
  onInsertShot, onFillGap, onClear, onHelp, overlays = [], graphics = [], selectedOverlay = null, onSelectOverlay, onOverlayEdit, onExport, onTrimEdge,
  selectedAudio = null, onSelectAudio, onAudioMove, onAudioTrim, joins = [], selectedJoin = null, onSelectJoin,
  music = null, onSelectMusic, onMusicFade, onMusicSlip, onSplit, onSplitAll, onDelete, onTap, onRecord, recording = null, height = 290, fit = null, onMarks, acting = null }: {
  tl: TimelineData
  marks: Marks
  /** a stretch dragged along the ruler with Shift held (or let go): what AI Edit and the tabs on the right then change */
  onMarks?: (m: Marks) => void
  marksOf: Record<string, 'added' | 'moved' | 'trimmed' | undefined>
  selected: string | null
  /** every shot picked with it (⌘-click / ⇧-click / ⌘A): drawn selected too */
  selectedMany?: string[]

  flash: string | null
  alt: boolean
  /** snapping switched off (S, or the magnet button): the playhead goes where it's pointed; ⌥ turns it back on for one drag */
  snapOff?: boolean
  onSnapToggle?: () => void
  /** a marker clicked: the playhead goes there */
  onMarker?: (id: string) => void
  /** a marker dragged along the ruler (at) or renamed (name): one turn */
  onMarkerEdit?: (id: string, patch: { at?: number; name?: string }) => void
  /** `how`: ⌘ / Ctrl held = add or take away one shot, ⇧ = everything from the picked shot to this one */
  onSelect: (key: string | null, anchor: DOMRect | null, how?: 'add' | 'range') => void
  onReorder: (key: string, toIndex: number) => void
  onInsertShot: (shotId: string, at: number) => void
  /** a shot from Media dropped onto an empty space: it takes the gap's seconds (board.fill_gap) */
  onFillGap?: (shotId: string, gapKey: string) => void
  onClear: () => void
  onHelp: () => void
  overlays?: Overlay[]
  /** the graphic animations: pills in the same lane, in their own colour; picked and edited by id like a caption */
  graphics?: Graphic[]
  selectedOverlay?: string | null
  onSelectOverlay?: (id: string) => void
  onOverlayEdit?: (id: string, patch: { start?: number; dur?: number }) => void
  onExport?: () => void
  /** a shot's start ('in') or end ('out') dragged to this source time */
  onTrimEdge?: (key: string, edge: 'in' | 'out', to: number) => void
  selectedAudio?: string | null
  /** a sound strip clicked: its tools show in the bar below */
  onSelectAudio?: (id: string, anchor: DOMRect) => void
  /** a sound strip dragged to start at this point of the edit */
  onAudioMove?: (id: string, at: number) => void
  /** an end of a sound strip dragged: where in the edit that end now sits */
  onAudioTrim?: (id: string, edge: 'in' | 'out', at: number) => void
  /** every cut (session.mix.joins): a dot between the two shots opens its transitions below */
  joins?: JoinInfo[]
  selectedJoin?: string | null
  onSelectJoin?: (after: string) => void
  /** the song under the edit, drawn along the Audio lane; clicking it opens its controls */
  music?: { id?: string; title: string; volume?: number; fade_in?: number; fade_out?: number; start?: number; duration?: number } | null
  onSelectMusic?: () => void
  /** a fade handle on the music strip let go: the fade's new length in seconds */
  onMusicFade?: (edge: 'in' | 'out', seconds: number) => void
  /** the music strip dragged sideways: which second of the song now plays at the start */
  onMusicSlip?: (start: number) => void
  /** the toolbar's Split (at the playhead) and Delete (the selection) */
  onSplit?: () => void
  /** split the shot and every sound strip under the playhead at once (Premiere's ⇧⌘K) */
  onSplitAll?: () => void
  /** the ruler or a shot was clicked: the playhead is now there */
  onTap?: () => void
  /** the Record button: start a voiceover from the playhead, or stop the one recording */
  onRecord?: () => void
  /** a voiceover on its way: counting down from 3, recording since `from`, or being saved */
  recording?: { from: number; count: number; live: boolean } | null
  onDelete?: () => void
  height?: number
  /** Watch it edit (makeShow.ts): fitted to the longest the edit gets while it's being put together, so
   *  clips landing and trims shrinking are seen at one scale; back to the edit itself when it's gone */
  fit?: { total: number; count: number } | null
  /** Watch it edit: the tool in hand and the shot it works on (`aim`: about to, `done`: just did), drawn on that shot */
  acting?: { tool: ShowTool | null; key?: string | null; phase?: 'aim' | 'done'; move?: string } | null
}) {
  const ph = useStore(phStore)
  const tr = useStore(transportStore)
  const sn = useStore(snapStore)
  const track = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(800)
  const [zoom, setZoom] = useState(1)
  const [dropAt, setDropAt] = useState<number | null>(null)
  const [tc, setTc] = useState<string | null>(null)   // timecode being typed
  const [tcBad, setTcBad] = useState(false)
  // ⌥ flips snapping for one gesture, whichever way the switch is
  const free = (a: boolean) => a !== snapOff
  const [markerDrag, setMarkerDrag] = useState<{ id: string; at: number } | null>(null)   // a marker flag mid-drag
  const [naming, setNaming] = useState<string | null>(null)   // a marker whose name is being typed
  const [musicDrag, setMusicDrag] = useState<{ edge: 'in' | 'out'; s: number } | null>(null)   // a music fade handle mid-drag
  const [slip, setSlip] = useState<{ x0: number; start0: number; start: number; moved: boolean } | null>(null)   // the song slid under the edit
  const scrubbing = useRef(false)
  // a stretch being dragged out on the ruler: where the drag started and where it is now
  // (kept here, not read back from `marks`: the pointer can be let go before the next render)
  const ranging = useRef<{ from: number; to: number } | null>(null)
  // A shot's end being dragged: where it would land, in source seconds.
  const [edge, setEdge] = useState<{ key: string; edge: 'in' | 'out'; to: number } | null>(null)
  const edging = useRef<{ x: number; base: number; pps: number } | null>(null)
  const items = tl.items
  useEffect(() => { if (!edging.current) setEdge(null) }, [items])

  useEffect(() => {
    const el = track.current
    if (!el) return
    const ro = new ResizeObserver(() => setWidth(el.clientWidth))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // The scale (pixels per second) stays put while the edit changes under it,
  // as in CapCut: trimming a shot grows or shrinks that shot and slides the
  // ones after it, it doesn't squeeze every shot to fit again (sarah,
  // 2026-10-17). It is fitted to the edit only when the timeline's width
  // changes, a different edit is shown, or she zooms herself.
  const fitNow = () => {
    const total = fit?.total ?? tl.total
    return total > 0 ? Math.max(0.5, (width - 2 * PAD - (fit?.count ?? items.length) * GAP) / total) : 10
  }
  const [scale, setScale] = useState<number | null>(null)
  const seen = useRef<{ keys: Set<string>; edit: number }>({ keys: new Set(), edit: 0 })
  const edit = useMemo(() => {
    const s = seen.current
    if (!items.some((it) => s.keys.has(it.key))) s.edit += 1   // nothing in common: another edit
    s.keys = new Set(items.map((it) => it.key))
    return s.edit
  }, [items])
  const hasEdit = tl.total > 0
  useEffect(() => { if (hasEdit || fit) setScale(fitNow()) }, [width, edit, hasEdit, fit?.total, fit?.count]) // eslint-disable-line react-hooks/exhaustive-deps
  // A zoom keeps one moment where it was on screen: the one under the
  // pointer for scroll / pinch, the playhead for the buttons and slider.
  const anchor = useRef<{ t: number; offset: number } | null>(null)
  const zoomRef = useRef(zoom)
  useLayoutEffect(() => { zoomRef.current = zoom }, [zoom])
  const zoomMax = maxZoom(fitNow(), tl.fps)
  const zoomTo = (z: number, at?: { t: number; offset: number }) => {
    z = clampZoom(z, zoomMax)
    if (z === zoomRef.current) return
    const el = track.current
    if (!anchor.current && el) {
      if (at) anchor.current = at
      else {
        const x = xOf(ph) - el.scrollLeft
        anchor.current = { t: ph, offset: x >= 0 && x <= el.clientWidth ? x : el.clientWidth / 2 }
      }
    } else if (anchor.current && at) anchor.current.offset = at.offset
    zoomRef.current = z
    setScale(fitNow())
    setZoom(z)
  }
  const pps = (scale ?? fitNow()) * zoom
  // Geometry: widths proportional to duration, with a floor so a short
  // shot stays hittable. Position <-> time is exact within each block.
  // A shot whose end is being dragged is drawn at its new length while the
  // drag lasts. Either end keeps it joined to the shot before, as in CapCut:
  // the shots after slide along live, never a gap or an overlap (sarah,
  // 2026-10-18).
  const layout = (edge: { key: string; edge: 'in' | 'out'; to: number } | null) => {
    const dur = (it: SeqItem) => {
      const d = it.seq_end - it.seq_start
      if (edge?.key !== it.key) return d
      const grow = growOf(it, edge)
      return Math.max(0, d + grow / (it.speed ?? 1))
    }
    const w = items.map((it) => Math.max(MIN_W, dur(it) * pps))
    const left: number[] = []
    w.forEach((_, k) => left.push(k ? left[k - 1] + w[k - 1] + GAP : 0))
    const end = Math.max(...w.map((x, j) => left[j] + x), 0)
    return { w, left, end }
  }
  const geo = useMemo(() => layout(edge), [items, pps, edge]) // eslint-disable-line react-hooks/exhaustive-deps
  // The timeline as it was before the drag: captions and sound strips keep
  // their real times while a shot is being trimmed, instead of stretching
  // with it and jumping back when it's let go (sarah, 2026-10-18).
  const still = useMemo(() => (edge ? layout(null) : geo), [items, pps, edge == null, geo]) // eslint-disable-line react-hooks/exhaustive-deps

  const xOf = (t: number, g = geo) => {
    const k = locate(items, t)
    if (k < 0) return PAD
    const it = items[k]
    const d = Math.max(it.seq_end - it.seq_start, 1e-6)
    return PAD + g.left[k] + Math.min(1, (t - it.seq_start) / d) * g.w[k]
  }
  const xAt = (t: number) => xOf(t, still)
  const tOf = (x: number): { t: number; localPps: number } => {
    x -= PAD
    let lo = 0
    let hi = items.length - 1
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1
      if (geo.left[mid] <= x) lo = mid
      else hi = mid - 1
    }
    const it = items[lo]
    if (!it) return { t: 0, localPps: pps }
    const d = it.seq_end - it.seq_start
    const f = Math.max(0, Math.min(1, (x - geo.left[lo]) / geo.w[lo]))
    return { t: it.seq_start + f * d, localPps: geo.w[lo] / Math.max(d, 1e-6) }
  }

  // Scrub: snapped to the nearest target within reach at *this* zoom;
  // Alt held = exactly where the pointer is.
  const scrubTo = (clientX: number, bypass: boolean) => {
    const el = track.current!
    const { t, localPps } = tOf(clientX - el.getBoundingClientRect().left + el.scrollLeft)
    const opts = { pxPerSec: localPps, disabled: bypass }
    const r = snap(tl.targets, t, opts)
    // as in every editor, the playhead lands on a frame, never between two
    const fps = rulerFps(tl.fps)
    transport.seek(r.target ? r.t : Math.min(tl.total, Math.round(r.t * fps) / fps))
    const near = r.target ? null : approaching(tl.targets, t, opts)
    snapStore.set(r.target ? { target: r.target, snapped: true } : near ? { target: near, snapped: false } : null)
  }

  useLayoutEffect(() => {
    const el = track.current
    const a = anchor.current
    anchor.current = null
    if (!el || !a) return
    el.scrollLeft = anchoredScroll(xOf(a.t), a.offset, el.clientWidth, geo.end + 2 * PAD)
  }, [pps]) // eslint-disable-line react-hooks/exhaustive-deps

  // ⌘ / Ctrl + scroll and a trackpad pinch zoom around the pointer; a plain
  // up-down scroll moves along the edit (sideways scroll already does), as
  // in CapCut. Safari reports a pinch as gesture events instead.
  const wheelRef = useRef<(e: WheelEvent) => void>(() => {})
  const onWheel = (e: WheelEvent) => {
    const el = track.current
    if (!el || !items.length) return
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault()
      const offset = e.clientX - el.getBoundingClientRect().left
      const t = anchor.current?.t ?? tOf(offset + el.scrollLeft).t
      zoomTo(zoomRef.current * wheelFactor(e.deltaY, e.deltaMode), { t, offset })
    } else if (!e.shiftKey && Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
      e.preventDefault()
      el.scrollLeft += e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? el.clientWidth : 1)
    }
  }
  const gestureRef = useRef<{ z: number } | null>(null)
  const pinchRef = useRef<(e: Event & { scale?: number; clientX?: number }, phase: 'start' | 'change') => void>(() => {})
  const onPinch = (e: Event & { scale?: number; clientX?: number }, phase: 'start' | 'change') => {
    const el = track.current
    if (!el || !items.length) return
    e.preventDefault()
    if (phase === 'start') { gestureRef.current = { z: zoomRef.current }; return }
    if (!gestureRef.current || !e.scale) return
    const offset = (e.clientX ?? el.getBoundingClientRect().left + el.clientWidth / 2) - el.getBoundingClientRect().left
    const t = anchor.current?.t ?? tOf(offset + el.scrollLeft).t
    zoomTo(gestureRef.current.z * e.scale, { t, offset })
  }
  // The keys every editor zooms with: ⌘= / ⌘− (Ctrl on Windows) in and out
  // around the playhead, ⇧Z to fit the whole video, as in Final Cut.
  const onKey = (e: KeyboardEvent) => {
    const tag = (e.target as HTMLElement | null)?.tagName
    if (tag === 'INPUT' || tag === 'TEXTAREA' || (e.target as HTMLElement | null)?.isContentEditable || !items.length) return
    const mod = e.metaKey || e.ctrlKey
    if (mod && (e.key === '=' || e.key === '+')) zoomTo(zoomRef.current * 1.5)
    else if (mod && (e.key === '-' || e.key === '_')) zoomTo(zoomRef.current / 1.5)
    else if (!mod && !e.altKey && e.shiftKey && e.key.toLowerCase() === 'z') zoomTo(1)
    else return
    e.preventDefault()
  }
  const keyRef = useRef<(e: KeyboardEvent) => void>(() => {})
  useEffect(() => {
    const key = (e: KeyboardEvent) => keyRef.current(e)
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])
  useLayoutEffect(() => { wheelRef.current = onWheel; pinchRef.current = onPinch; keyRef.current = onKey })
  useEffect(() => {
    const el = track.current
    if (!el) return
    const wheel = (e: WheelEvent) => wheelRef.current(e)
    const start = (e: Event) => pinchRef.current(e, 'start')
    const change = (e: Event) => pinchRef.current(e, 'change')
    const end = (e: Event) => { e.preventDefault(); gestureRef.current = null }
    el.addEventListener('wheel', wheel, { passive: false })
    el.addEventListener('gesturestart', start)
    el.addEventListener('gesturechange', change)
    el.addEventListener('gestureend', end)
    return () => {
      el.removeEventListener('wheel', wheel)
      el.removeEventListener('gesturestart', start)
      el.removeEventListener('gesturechange', change)
      el.removeEventListener('gestureend', end)
    }
  }, [])

  // The part of the edit on screen: zoomed in to frames, the ruler only
  // draws what can be seen (a long edit would be tens of thousands of ticks).
  const [view, setView] = useState({ left: 0, width: 800 })
  useEffect(() => {
    const el = track.current
    if (!el) return
    let raf = 0
    const read = () => { raf = 0; setView({ left: el.scrollLeft, width: el.clientWidth }) }
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(read) }
    read()
    el.addEventListener('scroll', onScroll, { passive: true })
    return () => { el.removeEventListener('scroll', onScroll); cancelAnimationFrame(raf) }
  }, [width, pps])

  // The ruler: labelled times (5s, 10s… down to 15f, 1f zoomed in) with small
  // ticks between them. A label that would land on the one before it (short
  // shots are drawn wider than their length) is skipped, as is a tick.
  const ruler = useMemo(() => {
    const fps = rulerFps(tl.fps)
    const { major, minor } = rulerScale(pps, fps)
    const from = Math.max(0, tOf(view.left - 2 * LABEL_GAP_PX).t)
    const to = Math.min(tl.total, tOf(view.left + view.width + 2 * LABEL_GAP_PX).t)
    const labels: { f: number; x: number }[] = []
    for (const f of rulerMarks(from, to, major, fps)) {
      const x = xOf(f / fps)
      if (!labels.length || x - labels[labels.length - 1].x >= LABEL_GAP_PX * 0.75) labels.push({ f, x })
    }
    const ticks: number[] = []
    for (const f of rulerMarks(from, to, minor, fps)) {
      if (f % major === 0) continue
      const x = xOf(f / fps)
      if (!ticks.length || x - ticks[ticks.length - 1] >= TICK_GAP_PX * 0.7) ticks.push(x)
    }
    // and the edit's own length at its end, when there's room for it
    const end = xOf(tl.total)
    const endF = Math.round(tl.total * fps)
    if (labels.length && endF % major && end - labels[labels.length - 1].x >= LABEL_GAP_PX && end <= view.left + view.width + 2 * LABEL_GAP_PX)
      labels.push({ f: endF, x: end })
    return { labels, ticks, fps }
  }, [tl.total, tl.fps, pps, geo, view]) // eslint-disable-line react-hooks/exhaustive-deps

  // Keep the playhead in view while it moves.
  useEffect(() => {
    const el = track.current
    if (!el || scrubbing.current) return
    const x = xOf(ph)
    if (x < el.scrollLeft + 40 || x > el.scrollLeft + el.clientWidth - 40) {
      el.scrollLeft = Math.max(0, x - el.clientWidth / 3)
    }
  }, [ph]) // eslint-disable-line react-hooks/exhaustive-deps

  const indexAt = (clientX: number) => {
    const el = track.current!
    const x = clientX - el.getBoundingClientRect().left + el.scrollLeft - PAD
    for (let k = 0; k < items.length; k++) if (x < geo.left[k] + geo.w[k] / 2) return k
    return items.length
  }
  // the empty space under the pointer, if any (a drop fills it rather than inserting beside it)
  const gapAt = (clientX: number): string | null => {
    const el = track.current!
    const x = clientX - el.getBoundingClientRect().left + el.scrollLeft - PAD
    for (let k = 0; k < items.length; k++) {
      if (items[k].kind === 'gap' && x >= geo.left[k] && x <= geo.left[k] + geo.w[k]) return items[k].key
    }
    return null
  }
  const accepts = (e: React.DragEvent) =>
    e.dataTransfer.types.includes(TL_MIME) || e.dataTransfer.types.includes(SHOT_MIME)

  const jump = () => {
    if (tc == null) return
    const t = parseTimecode(tc, tl.fps)
    if (t == null) { setTcBad(true); return }
    transport.seek(t)   // typed = meant exactly: no snapping
    snapStore.set(null)
    setTc(null)
    ;(document.activeElement as HTMLElement)?.blur()
  }

  // Words on screen get their own lane above the shots, stacked when they overlap.
  const [drag, setDrag] = useState<Drag | null>(null)
  useEffect(() => { setDrag((d) => (d?.pending ? null : d)) }, [overlays, graphics])
  // what the lane draws: every caption, then every graphic animation
  const pills = useMemo(() => [
    ...overlays.map((o) => ({ id: o.id, start: o.start, shown_end: o.shown_end, meta: KIND_META[o.kind], ends: o.kind !== 'chapters',
      text: o.kind === 'chapters' ? 'Chapter bar' : o.text })),
    ...graphics.map((g) => ({ id: g.id, start: g.start, shown_end: g.shown_end, meta: { ...ART, label: pieceName(g) }, ends: true,
      text: pieceName(g) + (g.text ? ` · ${g.text}` : '') })),
  ], [overlays, graphics])
  // Moving a caption, as in CapCut: it follows the pointer one to one, and
  // only its edges stick, only to what you'd line it up with (a cut, the
  // playhead, the start or end, another caption), never to beats or movement.
  const dragOverlay = (d: Drag, clientX: number, bypass: boolean) => {
    if (!d.moved && Math.abs(clientX - d.x0) < 3) return
    const el = track.current!
    const base = el.getBoundingClientRect().left - el.scrollLeft
    // the time under a point, through the same picture the pill is drawn on
    const at = (cx: number) => tOf(cx - base).t
    const dt = at(clientX) - at(d.x0)
    const len = d.end0 - d.start0
    const reach = DEFAULT_THRESHOLD_PX / Math.max(pps, 1e-6)
    const lines = bypass ? [] : [0, tl.total, ph,
      ...tl.targets.filter((g) => g.type === 'shot').map((g) => g.t),
      ...pills.filter((x) => x.id !== d.id).flatMap((x) => [x.start, x.shown_end])]
    const near = (t: number) => {
      let best: number | null = null
      for (const l of lines) if (Math.abs(l - t) <= reach && (best == null || Math.abs(l - t) < Math.abs(best - t))) best = l
      return best
    }
    let start = d.start0
    let end = d.end0
    let guide: number | null = null
    if (d.mode === 'move') {
      start = Math.max(0, Math.min(d.start0 + dt, tl.total - len))
      const a = near(start)
      const b = near(start + len)
      if (a != null && (b == null || Math.abs(a - start) <= Math.abs(b - start - len))) { start = a; guide = a }
      else if (b != null) { start = b - len; guide = b }
      start = Math.max(0, Math.min(start, tl.total - len))
      end = start + len
    } else if (d.mode === 'start') {
      start = Math.max(0, Math.min(d.start0 + dt, d.end0 - MIN_CAPTION_S))
      const a = near(start)
      if (a != null && a <= d.end0 - MIN_CAPTION_S) { start = a; guide = a }
    } else {
      end = Math.min(tl.total, Math.max(d.end0 + dt, d.start0 + MIN_CAPTION_S))
      const b = near(end)
      if (b != null && b >= d.start0 + MIN_CAPTION_S) { end = b; guide = b }
    }
    setDrag({ ...d, moved: true, start, end, guide })
  }
  const lanes = useMemo(() => {
    const ends: number[] = []
    const row = new Map<string, number>()
    for (const o of pills) {
      let r = ends.findIndex((e) => e <= o.start + 1e-3)
      if (r < 0) { r = Math.min(ends.length, 2); if (r === ends.length) ends.push(0) }
      ends[r] = Math.max(ends[r], o.shown_end)
      row.set(o.id, r)
    }
    return { row, n: ends.length }
  }, [pills])
  const strips: SoundStrip[] = tl.audio?.strips ?? []
  const voice: SoundStrip[] = tl.audio?.voice ?? []
  // the sound waves: asked for again only when what they're drawn from changes
  const [waves, setWaves] = useState<Peaks | null>(null)
  const wKey = wavesKey(tl, music ? `${music.id ?? music.title}` : null)
  useEffect(() => {
    let live = true
    const t = window.setTimeout(() => { api.peaks().then((p) => { if (live) setWaves(p) }).catch(() => {}) }, 150)
    return () => { live = false; window.clearTimeout(t) }
  }, [wKey])
  const silent = useMemo(() => new Set(tl.audio?.off ?? []), [tl.audio])
  // Measured from the bottom: Audio (strips, then the music), Captions, and
  // the picture takes what is left.
  // A taller panel stretches every lane, not only the picture, as in CapCut
  // (sarah, 2026-10-20): from the usual height up to the tallest, caption and
  // sound rows grow to 1.8x with their words; the picture still takes the rest.
  const stretch = 1 + 0.8 * Math.max(0, Math.min(1, (height - 290) / 270))
  const rowH = Math.round(LANE_ROW * stretch)
  const soundH = Math.round(SOUND_H * stretch)
  const chipText = Math.round(12 + (stretch - 1) * 5)
  const voiceRow = voice.length > 0 || !!recording
  const audioRows = (strips.length ? 1 : 0) + (voiceRow ? 1 : 0) + 1
  const audioH = audioRows * soundH + (audioRows - 1) * 4 + 8
  const capH = Math.max(1, lanes.n) * rowH + 8
  const audioBottom = 8
  const capBottom = audioBottom + audioH + LANE_GAP
  const shotsBottom = capBottom + capH + LANE_GAP
  const lanesH = VIDEO_TOP + MIN_VIDEO_H + shotsBottom
  const musicBottom = audioBottom + 4
  const stripBottom = musicBottom + soundH + 4
  // recorded voice on its own row above the shots' strips, as CapCut keeps its voiceover track
  const voiceBottom = (strips.length ? stripBottom : musicBottom) + soundH + 4
  const [moving, setMoving] = useState<{ id: string; x0: number; grab: number; at: number; moved: boolean } | null>(null)
  // an end of a sound strip being dragged (CapCut / iMovie trim): where that end is now
  const [stripEnd, setStripEnd] = useState<{ id: string; edge: 'in' | 'out'; t: number; moved: boolean } | null>(null)
  const overlayTime = (clientX: number, bypass: boolean) => {
    const el = track.current!
    const { t, localPps } = tOf(clientX - el.getBoundingClientRect().left + el.scrollLeft)
    return snap(tl.targets, t, { pxPerSec: localPps, disabled: bypass }).t
  }

  const rate = tr.rate
  const hl = sn?.target
  const hlX = hl ? xOf(hl.t) : null
  const inX = marks.in != null ? xOf(marks.in) : null
  const outX = marks.out != null ? xOf(marks.out) : null

  return (
    // The timeline reads like an editor's (Final Cut, CapCut): a crisp sans
    // with even-width numbers, so times don't jitter; the rest of the app
    // keeps its serif (sarah, 2026-10-18: "a more formal font").
    <section className="flex min-h-0 shrink-0 flex-col font-sans tabular-nums" style={{ height }}>
      <header className="flex h-10 shrink-0 items-center gap-2 border-b border-line px-2.5">
        <div className="flex items-center gap-1">
          <TB title="Play backwards (J — press again to go faster)" onClick={() => transport.play(rate < 0 ? Math.max(rate * 2, -8) : -1)}>◀◀</TB>
          <TB title="Play / pause (Space)" onClick={() => (tr.playing ? transport.stop() : transport.play(1))} wide>
            <Icon name={tr.playing ? 'pause' : 'play'} size={18} />
          </TB>
          <TB title="Play forwards (L — press again to go faster)" onClick={() => transport.play(rate > 0 ? Math.min(rate * 2, 8) : 1)}>▶▶</TB>
          {tr.playing && rate !== 1 && <span className="w-8 text-[11px] tabular-nums text-accent">{rate > 0 ? `${rate}×` : `−${-rate}×`}</span>}
        </div>
        <span className="h-4 w-px bg-line" aria-hidden />
        {onSplit && <Tool icon="split" label="Split" title="Split the shot at the playhead (B)" onClick={onSplit} disabled={!items.length} lit={acting?.tool === 'split'} />}
        {onSplitAll && (strips.length > 0 || voice.length > 0) && (
          <Tool icon="split" label="Split all" title="Split the shot and every sound strip under the playhead (⇧B)" onClick={onSplitAll} disabled={!items.length} />
        )}
        {onDelete && <Tool icon="trash" label="Delete" title="Delete the selected shot, or the marked part (Delete)" onClick={onDelete} disabled={!items.length} lit={acting?.tool === 'delete'} />}
        {onRecord && (recording ? (
          <button type="button" onClick={onRecord} title="Stop recording (Space). Your voice lands on its own strip where you started."
                  className="flex h-8 shrink-0 items-center gap-1.5 rounded-md bg-rose-600 px-2.5 text-[15px] text-white hover:bg-rose-700">
            <span className="size-2.5 rounded-[2px] bg-white" aria-hidden />
            {recording.live ? `Stop · ${clock(Math.max(0, ph - recording.from))}` : recording.count ? `Talk in ${recording.count}…` : 'Saving…'}
          </button>
        ) : (
          <Tool icon="mic" label="Record" disabled={!items.length} onClick={onRecord}
                title="Record your voice over the video, from the playhead. The video plays while you talk; the music goes quieter under your voice." />
        ))}
        <span className="h-4 w-px bg-line" aria-hidden />

        <input
          value={tc ?? smpte(ph, tl.fps)}
          // Focus empties the box (current time stays visible as the
          // placeholder), so what you type is the whole value.
          placeholder={smpte(ph, tl.fps)}
          onFocus={() => { setTc(''); setTcBad(false) }}
          onChange={(e) => { setTc(e.target.value); setTcBad(false) }}
          onBlur={() => setTc(null)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') jump()
            if (e.key === 'Escape') { setTc(null); (e.target as HTMLElement).blur() }
            e.stopPropagation()
          }}
          title="Go to a time: type 21.3, 0:21.3 or 00:00:21:09 and press Enter. It goes exactly there."
          className={`h-7 w-[96px] rounded-md border bg-panel px-2 text-[12.5px] tabular-nums outline-none ${tcBad ? 'border-rose-400 text-rose-200' : 'border-transparent text-zinc-100 hover:border-line focus:border-accent'}`}
        />
        <span className="hidden shrink-0 text-[12px] tabular-nums text-zinc-400 xl:inline" title="What's under the playhead">
          {items.length ? readout(items, tl.grid, ph) : '—'}
        </span>

        <div className="min-w-0 flex-1" />
        {flash && <span className="min-w-0 truncate text-[11px] text-accent">{flash}</span>}
        {(marks.in != null || marks.out != null) && (
          <span className="shrink-0 text-[11px] tabular-nums text-zinc-300">
            {marks.in != null && marks.out != null && marks.out > marks.in ? 'Selected' : 'Marked'} {marks.in != null ? clock(marks.in) : '…'} → {marks.out != null ? clock(marks.out) : '…'}
            {marks.in != null && marks.out != null && marks.out > marks.in ? ` (${(marks.out - marks.in).toFixed(2)}s) · Esc lets it go` : ''}
          </span>
        )}
        <button type="button" onClick={onSnapToggle} aria-pressed={!(alt !== snapOff)}
                className={`flex h-7 shrink-0 items-center gap-1.5 rounded-md px-2 text-[12.5px] hover:bg-raised ${alt !== snapOff ? 'text-amber-200' : 'text-zinc-300'}`}
                title="Snapping (S): the playhead and what you drag stick to a new shot, a marker, sound stopping or starting, movement, a music beat. Click or press S to switch it off; hold ⌥ (Alt) to flip it for one drag.">
          <Icon name="magnet" size={16} />
          {alt !== snapOff ? 'Snapping off' : 'Snapping'}
          {alt === snapOff && (['shot', 'silence', 'motion', 'beat'] as TargetType[]).map((t) => (
            <i key={t} className="hidden h-2.5 w-[3px] rounded-sm 2xl:inline-block" style={{ background: TICK[t] }} title={t} />
          ))}
        </button>
        <div className="flex shrink-0 items-center gap-1.5" title="Zoom the timeline. You can also hold ⌘ (or Ctrl) and scroll, or pinch on the trackpad, over the timeline">
          <button type="button" aria-label="Zoom out" onClick={() => zoomTo(zoom / 1.5)}
                  className="grid size-7 place-items-center rounded-md text-zinc-400 hover:bg-raised hover:text-zinc-100"><Icon name="minus" size={16} /></button>
          <input type="range" min={0} max={1} step="any" value={toSlider(zoom, zoomMax)} aria-label="Zoom"
                 onChange={(e) => zoomTo(fromSlider(Number(e.target.value), zoomMax))} className="w-20 accent-[#f3da74]" />
          <button type="button" aria-label="Zoom in" onClick={() => zoomTo(zoom * 1.5)}
                  className="grid size-7 place-items-center rounded-md text-zinc-400 hover:bg-raised hover:text-zinc-100"><Icon name="plus" size={16} /></button>
          <button type="button" onClick={() => zoomTo(1)} disabled={zoom === 1} title="Fit the whole video (⇧Z)"
                  className="h-7 rounded-md px-2 text-[12.5px] text-zinc-300 hover:bg-raised disabled:opacity-40">Fit</button>
        </div>
        {onExport && (
          <button type="button" onClick={onExport} disabled={!items.length} title="Render the edit, its captions and its music to one video file"
                  className="shrink-0 rounded-md bg-frost px-2 py-0.5 text-[11px] font-semibold text-accent-ink disabled:opacity-30">Export…</button>
        )}
        <button type="button" onClick={onHelp} title="Keyboard shortcuts"
                className="grid size-7 shrink-0 place-items-center rounded-md text-[12.5px] text-zinc-400 hover:bg-raised hover:text-zinc-100" aria-label="Keyboard shortcuts">?</button>
        <button type="button" onClick={onClear} disabled={!items.length}
                title="Take every shot off the timeline (Undo puts them back)" className="h-7 shrink-0 rounded-md px-2 text-[12.5px] text-zinc-400 hover:bg-raised hover:text-zinc-100 disabled:opacity-30">Clear</button>
      </header>

      <div className="flex min-h-0 flex-1 overflow-y-auto">
      {items.length > 0 && (
        <div className="relative shrink-0 border-r border-line" style={{ width: LABEL_W, minHeight: lanesH }} aria-hidden>
          <LaneLabel icon="video" style={{ top: VIDEO_TOP, bottom: shotsBottom }}>Video</LaneLabel>
          <LaneLabel icon="lines" style={{ bottom: capBottom, height: capH }}>Captions</LaneLabel>
          <LaneLabel icon="music" style={{ bottom: audioBottom, height: audioH }}>Audio</LaneLabel>
        </div>
      )}
      <div
        ref={track}
        className="relative min-h-0 flex-1 select-none overflow-x-auto overflow-y-hidden"
        style={items.length ? { minHeight: lanesH } : undefined}
        onDragOver={(e) => {
          if (!accepts(e)) return
          e.preventDefault()
          setDropAt(indexAt(e.clientX))
        }}
        onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setDropAt(null) }}
        onDrop={(e) => {
          e.preventDefault()
          const at = indexAt(e.clientX)
          setDropAt(null)
          const moving = e.dataTransfer.getData(TL_MIME)
          const shot = e.dataTransfer.getData(SHOT_MIME)
          const gap = shot && onFillGap ? gapAt(e.clientX) : null
          if (moving) onReorder(moving, at)
          else if (shot && gap) onFillGap!(shot, gap)
          else if (shot) onInsertShot(shot, at)
        }}
      >
        {items.length === 0 ? (
          <div className="absolute inset-3 grid place-items-center rounded-lg border border-dashed border-zinc-700 text-[15px] text-zinc-300">
            Drag clips here from Media, or pick one there and press Add to the timeline
          </div>
        ) : (
          <div className="relative h-full" style={{ width: geo.end + 2 * PAD }}>
            {/* ruler: every snap target, click or drag to scrub */}
            <div
              className="absolute inset-x-0 top-0 h-7 cursor-ew-resize border-b border-line bg-ink/60"
              title="Click or drag to move the playhead. Hold Shift and drag to select a stretch of time."
              onPointerDown={(e) => {
                scrubbing.current = true
                e.currentTarget.setPointerCapture(e.pointerId)
                if (tr.playing) transport.stop()
                // Shift: a stretch starts here; without it, a dragged stretch is let go (marks set with I / O stay)
                const at = e.shiftKey && onMarks ? overlayTime(e.clientX, free(e.altKey)) : null
                ranging.current = at == null ? null : { from: at, to: at }
                if (at == null && marks.drag) onMarks?.({ in: null, out: null })
                scrubTo(e.clientX, free(e.altKey))
              }}
              onPointerMove={(e) => {
                if (!scrubbing.current) return
                scrubTo(e.clientX, free(e.altKey))
                const r = ranging.current
                if (r == null) return
                r.to = Math.max(0, Math.min(tl.total, overlayTime(e.clientX, free(e.altKey))))
                onMarks?.({ in: Math.min(r.from, r.to), out: Math.max(r.from, r.to), drag: true })
              }}
              onPointerUp={() => {
                if (!scrubbing.current) return
                scrubbing.current = false
                // too short to be a stretch (a Shift-click): nothing is selected
                const r = ranging.current
                if (r != null && Math.abs(r.to - r.from) <= 2 / tl.fps) onMarks?.({ in: null, out: null })
                ranging.current = null
                onTap?.()
              }}
            >
              <svg className="absolute inset-0 h-full" width={geo.end + 2 * PAD}>
                {inX != null && outX != null && outX > inX && (
                  <rect x={inX} y={0} width={outX - inX} height={28} fill="#e8843a" opacity={0.22} />
                )}
                <g className="text-zinc-300">
                  {ruler.ticks.length > 0 && (
                    <path d={ruler.ticks.map((x) => `M${x},0v4`).join('')} stroke="currentColor" strokeWidth={1} opacity={0.4} />
                  )}
                  {ruler.labels.map(({ f, x }) => (
                    <g key={f}>
                      <line x1={x} x2={x} y1={0} y2={9} stroke="currentColor" strokeWidth={1} opacity={0.7} />
                      <text x={x + 4} y={14} fill="currentColor" fontSize={12} fontWeight={500}>{rulerLabel(f, ruler.fps)}</text>
                    </g>
                  ))}
                </g>
                {tl.targets.map((g: Target, i) => (
                  <line key={i} x1={xOf(g.t)} x2={xOf(g.t)} y1={28 - TICK_H[g.type]} y2={28}
                        stroke={TICK[g.type]} strokeWidth={g.type === 'shot' ? 1.5 : 1} opacity={g === hl ? 1 : 0.55} />
                ))}
                {(tl.markers ?? []).map((m) => {
                  // a marker: a small flag on the ruler, as in Premiere and CapCut. Click = the playhead goes
                  // there; drag = move it (snapping like the playhead); double-click = name it.
                  const at = markerDrag?.id === m.id ? markerDrag.at : m.at
                  const x = xOf(at)
                  return (
                    <g key={m.id} data-marker={m.id} className="cursor-pointer" style={{ pointerEvents: 'all' }}
                       onDoubleClick={(e) => { e.stopPropagation(); setNaming(m.id) }}
                       onPointerDown={(e) => {
                         e.stopPropagation()
                         if (e.button !== 0) return
                         const svg = (e.currentTarget as SVGGElement).ownerSVGElement!
                         const x0 = e.clientX
                         let moved = false
                         let to = m.at
                         const move = (ev: PointerEvent) => {
                           if (!moved && Math.abs(ev.clientX - x0) < 4) return
                           moved = true
                           const { t: raw0, localPps } = tOf(ev.clientX - svg.getBoundingClientRect().left)
                           const raw = Math.max(0, Math.min(tl.total, raw0))
                           // sticks to cuts, beats and the other markers, never to where it started
                           to = snap(tl.targets.filter((g) => !(g.type === 'marker' && Math.abs(g.t - m.at) < 1e-3)), raw,
                             { pxPerSec: localPps, disabled: free(ev.altKey) }).t
                           setMarkerDrag({ id: m.id, at: to })
                         }
                         const up = () => {
                           window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up)
                           setMarkerDrag(null)
                           if (!moved) onMarker?.(m.id)
                           else if (Math.abs(to - m.at) > 1e-3) onMarkerEdit?.(m.id, { at: Math.round(to * 1000) / 1000 })
                         }
                         window.addEventListener('pointermove', move); window.addEventListener('pointerup', up)
                       }}>
                      <title>{`${m.name || 'Marker'} · ${clock(at)}. Click to go there, drag to move it, double-click to name it; M on it removes it`}</title>
                      <path d={`M${x - 5},2 h10 v8 l-5,5 l-5,-5 z`} fill="#f3da74" />
                      <line x1={x} x2={x} y1={15} y2={28} stroke="#f3da74" strokeWidth={1.5} />
                      {m.name && <text x={x + 8} y={11} fill="#f3da74" fontSize={11.5}>{m.name}</text>}
                    </g>
                  )
                })}
                {inX != null && <path d={`M${inX},2 v24 h5`} stroke="#f3da74" fill="none" strokeWidth={2} />}
                {outX != null && <path d={`M${outX},2 v24 h-5`} stroke="#f3da74" fill="none" strokeWidth={2} />}
              </svg>
              {naming && (() => {
                const m = (tl.markers ?? []).find((x) => x.id === naming)
                if (!m) return null
                const done = (v: string | null) => { setNaming(null); if (v != null && v.trim() !== m.name) onMarkerEdit?.(m.id, { name: v.trim() }) }
                return (
                  <input autoFocus defaultValue={m.name} placeholder="Name this marker" aria-label="Marker name" maxLength={60}
                         onPointerDown={(e) => e.stopPropagation()}
                         onKeyDown={(e) => { e.stopPropagation(); if (e.key === 'Enter') done(e.currentTarget.value); if (e.key === 'Escape') done(null) }}
                         onBlur={(e) => done(e.currentTarget.value)}
                         className="absolute top-0 z-30 h-7 w-44 rounded-md border border-accent bg-ink px-2 text-[13px] text-zinc-100 outline-none"
                         style={{ left: xOf(m.at) + 8 }} />
                )
              })()}
            </div>

            {/* the selected stretch, through every lane: what's said in AI Edit, or picked on the right, changes these seconds */}
            {inX != null && outX != null && outX > inX && (
              <div data-stretch className="pointer-events-none absolute bottom-0 top-7 z-10 border-x-2 border-[#f3da74] bg-[#f3da74]/12"
                   style={{ left: inX, width: outX - inX }} />
            )}
            {/* the Captions and Audio lanes' bands */}
            <div className="pointer-events-none absolute inset-x-0 rounded-md bg-midnight/45" style={{ bottom: capBottom, height: capH }} />
            <div className="pointer-events-none absolute inset-x-0 rounded-md bg-raised/70" style={{ bottom: audioBottom, height: audioH }} />
            {music && (() => {
              // The music strip, with a fade handle at each end as in iMovie and
              // CapCut: drag the corner inward and the ramp shows how long the
              // music takes to come in / go out. Let go = one undoable turn.
              const w = Math.max(40, still.end)
              const pps0 = tl.total > 0 ? w / tl.total : 1
              const fin = musicDrag?.edge === 'in' ? musicDrag.s : music.fade_in ?? 0
              const fout = musicDrag?.edge === 'out' ? musicDrag.s : music.fade_out ?? 2
              const fx = (s: number) => Math.min(w / 2, s * pps0)
              const grab = (edge: 'in' | 'out') => (e: React.PointerEvent) => {
                e.stopPropagation(); e.preventDefault()
                const x0 = e.clientX
                const s0 = edge === 'in' ? fin : fout
                const half = tl.total / 2
                let s = s0
                const move = (ev: PointerEvent) => {
                  const d = (ev.clientX - x0) / pps0 * (edge === 'in' ? 1 : -1)
                  s = Math.round(Math.max(0, Math.min(10, half, s0 + d)) * 10) / 10
                  setMusicDrag({ edge, s })
                }
                const up = () => {
                  window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up)
                  setMusicDrag(null)
                  if (Math.abs(s - s0) >= 0.05) onMusicFade?.(edge, s)
                }
                window.addEventListener('pointermove', move); window.addEventListener('pointerup', up)
              }
              const h = soundH
              return (
                <div data-music className="absolute" style={{ left: PAD, width: w, bottom: musicBottom, height: h }}>
                  <button type="button"
                          onPointerDown={(e) => {
                            e.stopPropagation()
                            if (e.button !== 0 || !onMusicSlip) return
                            e.currentTarget.setPointerCapture(e.pointerId)
                            const s0 = music.start ?? 0
                            setSlip({ x0: e.clientX, start0: s0, start: s0, moved: false })
                          }}
                          onPointerMove={(e) => {
                            if (!slip) return
                            if (!slip.moved && Math.abs(e.clientX - slip.x0) < 4) return
                            // dragged left = a later part of the song comes under the edit, as sliding a clip's content
                            const at = slip.start0 - (e.clientX - slip.x0) / pps0
                            const most = Math.max(0, (music.duration ?? 0) - 1)
                            setSlip({ ...slip, moved: true, start: Math.round(Math.max(0, Math.min(most, at)) * 10) / 10 })
                          }}
                          onPointerUp={() => {
                            if (!slip) return
                            setSlip(null)
                            if (slip.moved && Math.abs(slip.start - slip.start0) >= 0.05) onMusicSlip?.(slip.start)
                          }}
                          onClick={() => { if (!slip?.moved) onSelectMusic?.() }}
                          title={`${music.title}: click for the music's controls, drag sideways to choose which part of the song plays`}
                          className="absolute inset-0 flex items-center gap-2 overflow-hidden rounded-md px-2.5 text-zinc-100 hover:brightness-110"
                          style={{ fontSize: chipText + 2, background: 'repeating-linear-gradient(90deg, #5a4630 0 2px, #3f3326 2px 5px)' }}>
                    {waves?.music && (
                      // the song as it plays under the edit, from its in-point
                      <svg data-wave="music" className="pointer-events-none absolute inset-0 h-full w-full"
                           style={slip?.moved ? { transform: `translateX(${(slip.start0 - slip.start) * pps0}px)` } : undefined} viewBox={`0 0 ${waves.music.length} 100`}
                           preserveAspectRatio="none" aria-hidden>
                        <path d={wavePath(waves.music, music.volume ?? 1)} fill="#f1ece2" fillOpacity={0.35} />
                      </svg>
                    )}
                    <Icon name="music" size={16} className="relative" />
                    <span className="relative truncate">{music.title}</span>
                    {slip?.moved && (
                      <span className="mono relative ml-auto shrink-0 rounded bg-ink px-1.5 py-0.5 text-[12px] text-zinc-100">
                        song from {Math.floor(slip.start / 60)}:{(slip.start % 60).toFixed(1).padStart(4, '0')}</span>
                    )}
                  </button>
                  {/* the fades, drawn as the volume line: up from nothing, down to nothing */}
                  <svg className="pointer-events-none absolute inset-0" width={w} height={h} aria-hidden>
                    {fin > 0 && <polygon points={`0,0 ${fx(fin)},0 0,${h}`} fill="#1d1c1a" fillOpacity={0.55} />}
                    {fout > 0 && <polygon points={`${w},0 ${w - fx(fout)},0 ${w},${h}`} fill="#1d1c1a" fillOpacity={0.55} />}
                    <polyline points={`0,${h} ${fx(fin)},1 ${w - fx(fout)},1 ${w},${h}`} fill="none" stroke="#f1ece2" strokeWidth={1.5} />
                  </svg>
                  {onMusicFade && (['in', 'out'] as const).map((edge) => {
                    const s = edge === 'in' ? fin : fout
                    const x = edge === 'in' ? fx(fin) : w - fx(fout)
                    return (
                      <div key={edge} role="slider" aria-label={`Music fade ${edge}`} aria-valuenow={s} aria-valuemin={0} aria-valuemax={10}
                           data-fade={edge} onPointerDown={grab(edge)}
                           title={`Fade ${edge}: ${s.toFixed(1)} s. Drag to change it`}
                           className="absolute top-0 z-10 grid h-3.5 w-3.5 -translate-x-1/2 cursor-ew-resize place-items-center rounded-full border-2 border-[#f1ece2] bg-ink hover:scale-125"
                           style={{ left: x, marginTop: -4 }}>
                        {musicDrag?.edge === edge && (
                          <span className="mono pointer-events-none absolute -top-7 whitespace-nowrap rounded bg-ink px-1.5 py-0.5 text-[12px] text-zinc-100">
                            {s.toFixed(1)} s
                          </span>
                        )}
                      </div>
                    )
                  })}
                </div>
              )
            })()}

            {pills.map((o) => {
              const d = drag?.id === o.id ? drag : null
              const a = d ? d.start : o.start
              const z = d ? d.end : o.shown_end
              const x = xAt(a)
              const w = Math.max(12, xAt(Math.min(z, tl.total)) - x)
              const { meta, ends } = o   // both ends drag, as in CapCut / iMovie (not the chapter bar)
              const sel = selectedOverlay === o.id
              return (
                <div key={o.id}
                     title={`${meta.label}: ${o.text}\nDrag to move it, drag either end to change how long it shows. It sticks to cuts, the playhead and other captions; hold ⌥ to place it exactly.`}
                     onPointerDown={(e) => {
                       if (e.button !== 0 || drag?.pending) return
                       e.stopPropagation(); e.preventDefault()
                       e.currentTarget.setPointerCapture(e.pointerId)
                       const box = e.currentTarget.getBoundingClientRect()
                       const grip = Math.min(10, box.width / 4)
                       const mode = ends && e.clientX < box.left + grip ? 'start' : ends && e.clientX > box.right - grip ? 'end' : 'move'
                       setDrag({ id: o.id, mode, x0: e.clientX, start0: o.start, end0: o.shown_end, start: o.start, end: o.shown_end, moved: false, guide: null, pending: false })
                     }}
                     onPointerMove={(e) => { if (d && !d.pending) dragOverlay(d, e.clientX, free(e.altKey)) }}
                     onPointerUp={() => {
                       if (!d || d.pending) return
                       if (!d.moved) { setDrag(null); onSelectOverlay?.(o.id); return }
                       const r3 = (v: number) => Math.round(v * 1000) / 1000
                       const same = Math.abs(d.start - d.start0) < 1e-3 && Math.abs(d.end - d.end0) < 1e-3
                       if (same) { setDrag(null); return }
                       // Its length is sent as well, so it lands exactly as drawn: a caption
                       // that lasted to the end of its shot would otherwise take the length
                       // of whatever shot it was dropped on.
                       const patch = d.mode === 'end' ? { dur: r3(d.end - d.start) } : { start: r3(d.start), dur: r3(d.end - d.start) }
                       setDrag({ ...d, guide: null, pending: true })   // held where it was dropped until the edit comes back
                       window.setTimeout(() => setDrag((x) => (x?.pending && x.id === d.id ? null : x)), 3000)
                       onOverlayEdit?.(o.id, patch)
                     }}
                     onPointerCancel={() => setDrag(null)}
                     className={`absolute flex touch-none items-center gap-1 overflow-hidden rounded-md px-2 leading-none text-stone-900 ${
                       d?.moved && !d.pending ? 'cursor-grabbing shadow-lg ring-2 ring-white' : 'cursor-grab'} ${sel ? 'ring-2 ring-accent' : ''}`}
                     style={{ left: x, width: w, bottom: capBottom + capH - 4 - ((lanes.row.get(o.id) ?? 0) + 1) * rowH + 3, height: rowH - 3,
                       fontSize: chipText, background: meta.color, zIndex: d ? 6 : undefined }}>
                  <span className="shrink-0 font-semibold">{meta.icon}</span>
                  <span className="truncate">{o.text}</span>
                  {ends && <span className={`absolute inset-y-0 left-0 w-1.5 cursor-ew-resize ${sel || d ? 'bg-black/25' : 'hover:bg-black/20'}`} />}
                  {ends && <span className={`absolute inset-y-0 right-0 w-1.5 cursor-ew-resize ${sel || d ? 'bg-black/25' : 'hover:bg-black/20'}`} />}
                </div>
              )
            })}
            {drag?.moved && !drag.pending && (
              // where it is, while it moves: start and length, readable
              <div className="pointer-events-none absolute z-20 -translate-x-1/2 whitespace-nowrap rounded bg-black/80 px-1.5 py-0.5 text-[12px] tabular-nums text-zinc-100"
                   style={{ left: xAt((drag.start + drag.end) / 2), bottom: capBottom + capH + 2 }}>
                {clock(drag.start)} · {(drag.end - drag.start).toFixed(1)}s
              </div>
            )}
            {drag?.guide != null && !drag.pending && (
              <div className="pointer-events-none absolute top-0 bottom-0 z-20 w-px bg-amber-400" style={{ left: xAt(drag.guide) }} />
            )}

            {items.map((it: SeqItem, k) => (k === 0 || items[k - 1].beat_id !== it.beat_id) && (
              <div key={`beat-${it.beat_id}-${k}`} className="pointer-events-none absolute top-8 truncate text-[10px] font-medium text-zinc-400"
                   style={{ left: geo.left[k] + PAD, maxWidth: 220, top: 31 }}>
                {it.beat_title}
              </div>
            ))}

            {items.map((it, k) => {
              const thumb = it.kind === 'shot' ? `/api/thumbs/${it.clip_id}/shot${String(Number(it.shot_id!.split(':')[1])).padStart(3, '0')}.jpg` : null
              const mark = marksOf[it.key]
              const ed = edge?.key === it.key ? edge : null
              const grow = ed ? growOf(it, ed) : 0
              const sp = it.speed ?? 1   // source seconds per second of the edit
              const w = geo.w[k]
              const lo = it.src_min ?? it.src_start
              const hi = it.src_max ?? it.src_end
              // Drag either end: shorter, or longer up to the whole shot as filmed.
              const handle = (side: 'in' | 'out') => onTrimEdge && it.kind === 'shot' && (
                <div
                  title={side === 'in' ? 'Drag to change where this shot starts' : 'Drag to change where this shot ends'}
                  className={`absolute inset-y-0 z-10 w-2.5 cursor-ew-resize bg-white/0 hover:bg-white/60 ${side === 'in' ? 'left-0 rounded-l-md' : 'right-0 rounded-r-md'} ${ed?.edge === side ? 'bg-white/80' : ''}`}
                  onPointerDown={(e) => {
                    if (e.button !== 0) return
                    e.stopPropagation(); e.preventDefault()
                    e.currentTarget.setPointerCapture(e.pointerId)
                    // backwards, the left end is where the source ends, and dragging it left takes in more of it
                    edging.current = { x: e.clientX, base: (side === 'in') !== !!it.reverse ? it.src_start : it.src_end,
                                       pps: (it.reverse ? -pps : pps) / sp }
                    setEdge({ key: it.key, edge: side, to: edging.current.base })
                  }}
                  onPointerMove={(e) => {
                    const g = edging.current
                    if (!g) return
                    const t = g.base + (e.clientX - g.x) / g.pps
                    const to = (side === 'in') !== !!it.reverse ? Math.max(lo, Math.min(t, it.src_end - 0.2)) : Math.min(hi, Math.max(t, it.src_start + 0.2))
                    setEdge({ key: it.key, edge: side, to })
                  }}
                  onPointerUp={() => {
                    const g = edging.current
                    edging.current = null
                    const cur = edge
                    if (g && cur && Math.abs(cur.to - g.base) > 1 / 30) {
                      // hold the new length until the trimmed edit comes back, so the shot doesn't flick back first
                      onTrimEdge(it.key, side, cur.to)
                      window.setTimeout(() => setEdge((x) => (x === cur ? null : x)), 3000)
                    } else setEdge(null)
                  }}
                />
              )
              return (
                <div
                  key={it.key}
                  data-key={it.key}
                  draggable={!edge}
                  onDragStart={(e) => { if (edging.current) { e.preventDefault(); return } e.dataTransfer.setData(TL_MIME, it.key); e.dataTransfer.effectAllowed = 'move' }}
                  onPointerDown={(e) => {
                    if (e.button !== 0) return
                    const rect = e.currentTarget.getBoundingClientRect()
                    const how = e.metaKey || e.ctrlKey ? 'add' : e.shiftKey ? 'range' : undefined
                    if (!how) scrubTo(e.clientX, free(e.altKey))   // a click also puts the playhead there
                    onSelect(it.key, new DOMRect(e.clientX - 1, rect.top, 2, rect.height), how)
                    onTap?.()
                  }}
                  className={`group absolute cursor-pointer overflow-hidden rounded-md ${it.kind === 'gap'
                    ? 'bg-[repeating-linear-gradient(45deg,#282623,#282623_6px,#33302b_6px,#33302b_12px)]' : 'bg-black'} ${
                    selected === it.key || selectedMany.includes(it.key) ? 'ring-1 ring-zinc-50/70' : 'ring-1 ring-zinc-800 hover:ring-zinc-600'}`}
                  style={{
                    top: VIDEO_TOP, bottom: shotsBottom, left: geo.left[k] + PAD, width: w, zIndex: ed ? 5 : undefined,
                    backgroundImage: thumb ? `url(${thumb})` : undefined,
                    backgroundSize: 'auto 100%', backgroundRepeat: 'repeat-x', backgroundPosition: 'center',
                  }}
                  title={it.kind === 'gap'
                    ? `Empty space · ${(it.seq_end - it.seq_start).toFixed(2)}s${it.beat_title ? ` — “${it.beat_title}”` : ''}\nNothing you filmed shows this. Drag a clip from Media onto it.`
                    : `Shot ${it.n} · ${(it.seq_end - it.seq_start).toFixed(2)}s`}
                >
                  {mark && <div className={`absolute inset-x-0 top-0 h-1 ${MARK_CLS[mark]}`} />}
                  {/* the selected shot is held in viewfinder brackets, as everywhere in the app */}
                  {(selected === it.key || selectedMany.includes(it.key)) && <Brackets className="z-[1] text-zinc-50 [inset:4px]" size={10} />}
                  {it.kind === 'gap' && it.beat_title && (
                    // the voiceover line this space is for, so the creator knows what to fill it with
                    <div className="pointer-events-none absolute inset-x-1.5 top-1 truncate text-zinc-400" style={{ fontSize: chipText - 2 }}>“{it.beat_title}”</div>
                  )}
                  {handle('in')}
                  {handle('out')}
                  {it.kind === 'shot' && !ed && waves?.shots[it.key] && !it.mute && !silent.has(it.key) && (
                    // the shot's own sound, standing on its bottom edge under the numbers (volume included)
                    <svg data-wave="shot" className="pointer-events-none absolute inset-x-0 bottom-0 h-[42%] w-full bg-black/45" viewBox={`0 0 ${waves.shots[it.key].length} 100`}
                         preserveAspectRatio="none" aria-hidden>
                      <path d={wavePath(waves.shots[it.key], it.gain ?? 1, 100)} fill="#b8cde2" fillOpacity={0.8} />
                    </svg>
                  )}
                  {acting?.key === it.key && <ActingMark tool={acting.tool} phase={acting.phase} move={acting.move} />}
                  {ed && <div className="pointer-events-none absolute left-1/2 top-1 -translate-x-1/2 rounded bg-black/80 px-1.5 text-[12px] tabular-nums text-zinc-100">{((it.src_end - it.src_start + grow) / sp).toFixed(1)}s</div>}
                  <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 to-transparent px-1.5 pb-1 pt-3 tabular-nums text-zinc-200" style={{ fontSize: chipText - 2 }}>
                    {it.kind === 'gap' ? 'gap ' : it.n != null ? `${it.n} · ` : ''}{(it.seq_end - it.seq_start).toFixed(1)}s{it.freeze ? ' · held frame' : ''}{it.reverse ? ' · backwards' : ''}{it.stabilize ? ' · steady' : ''}{sp !== 1 ? ` · ${sp}×` : ''}{it.mute ? ' · muted' : it.gain != null ? ` · ${Math.round(it.gain * 100)}%` : ''}{silent.has(it.key) ? ' · sound below' : ''}
                  </div>
                </div>
              )
            })}

            {/* the cut between two shots: click to pick how the picture changes there */}
            {onSelectJoin && items.map((it, k) => {
              const nx = items[k + 1]
              if (!nx || it.kind !== 'shot' || nx.kind !== 'shot') return null
              const j = joins.find((x) => x.after === it.key)
              if (!j) return null
              const on = selectedJoin === it.key, styled = j.picture !== 'cut'
              return (
                <button key={`join-${it.key}`} type="button"
                        title={styled ? 'How the picture changes here — click to change it' : 'A plain cut — click to pick a transition'}
                        onPointerDown={(e) => e.stopPropagation()}
                        onClick={(e) => { e.stopPropagation(); onSelectJoin(it.key) }}
                        className={`absolute z-20 flex size-[22px] -translate-x-1/2 items-center justify-center rounded-full border-2 text-[11px] leading-none shadow ${
                          on ? 'border-accent bg-frost text-accent-ink ring-4 ring-accent/30'
                            : styled ? 'border-accent bg-panel text-accent' : 'border-zinc-600 bg-panel text-zinc-400 hover:border-accent'}`}
                        style={{ left: geo.left[k + 1] + PAD - GAP / 2, top: VIDEO_TOP + 4 }}>
                  {styled ? '✦' : '·'}
                </button>
              )
            })}

            {[...strips, ...voice].map((a) => {
              const m = moving?.id === a.id ? moving : null
              const ed = stripEnd?.id === a.id ? stripEnd : null
              const at = m ? m.at : ed?.edge === 'in' ? ed.t : a.at
              const end = ed?.edge === 'out' ? ed.t : a.at + a.dur
              const x = xAt(Math.min(at, tl.total))
              const w = Math.max(28, Math.min(still.end + PAD, xAt(Math.min(end, tl.total))) - x)
              // the ends: drag either one to trim the strip (never past the sound it came from)
              const edgeOf = (edge: 'in' | 'out') => onAudioTrim && (
                <span data-strip-edge={edge} aria-label={edge === 'in' ? 'Drag to trim the start' : 'Drag to trim the end'}
                      className={`absolute inset-y-0 z-10 w-2 cursor-ew-resize ${edge === 'in' ? 'left-0 rounded-l-md' : 'right-0 rounded-r-md'} bg-white/0 hover:bg-white/50 ${ed?.edge === edge ? 'bg-white/60' : ''}`}
                      onPointerDown={(e) => {
                        if (e.button !== 0) return
                        e.stopPropagation()
                        e.currentTarget.setPointerCapture(e.pointerId)
                        setStripEnd({ id: a.id, edge, t: edge === 'in' ? a.at : a.at + a.dur, moved: false })
                      }}
                      onPointerMove={(e) => {
                        if (!ed || ed.edge !== edge) return
                        const t = overlayTime(e.clientX, free(e.altKey))
                        const lo = edge === 'in' ? a.at - (a.room_in ?? 0) : a.at + 0.1
                        const hi = edge === 'in' ? a.at + a.dur - 0.1 : a.at + a.dur + (a.room_out ?? 0)
                        setStripEnd({ ...ed, moved: true, t: Math.max(Math.max(0, lo), Math.min(hi, t)) })
                      }}
                      onPointerUp={(e) => {
                        e.stopPropagation()
                        if (!ed) return
                        setStripEnd(null)
                        const was = edge === 'in' ? a.at : a.at + a.dur
                        if (ed.moved && Math.abs(ed.t - was) > 1 / 60) onAudioTrim(a.id, edge, Math.round(ed.t * 1000) / 1000)
                      }} />
              )
              const label = a.voice ? `Your voice${voice.length > 1 ? ` ${a.n}` : ''} · ${a.dur.toFixed(1)}s` : a.name ?? `Sound of shot ${a.n ?? ''}`.trim()
              return (
                <div key={a.id}
                     title={`${label} · ${a.mute ? 'muted' : `${Math.round(a.gain * 100)}%`}\nClick to change its volume and fades. Drag to move it, drag an end to trim it, B splits it at the playhead (it sticks to cuts; hold ⌥ for exact).`}
                     onPointerDown={(e) => {
                       if (e.button !== 0) return
                       e.stopPropagation()
                       e.currentTarget.setPointerCapture(e.pointerId)
                       setMoving({ id: a.id, x0: e.clientX, grab: e.clientX - e.currentTarget.getBoundingClientRect().left, at: a.at, moved: false })
                     }}
                     onPointerMove={(e) => {
                       if (!m) return
                       if (!m.moved && Math.abs(e.clientX - m.x0) < 4) return
                       setMoving({ ...m, moved: true, at: Math.max(0, Math.min(tl.total - 0.1, overlayTime(e.clientX - m.grab, free(e.altKey)))) })
                     }}
                     onPointerUp={(e) => {
                       if (!m) return
                       setMoving(null)
                       if (!m.moved) { onSelectAudio?.(a.id, e.currentTarget.getBoundingClientRect()); return }
                       if (Math.abs(m.at - a.at) > 1 / 60) onAudioMove?.(a.id, Math.round(m.at * 1000) / 1000)
                     }}
                     className={`absolute flex cursor-grab items-center gap-1.5 overflow-hidden rounded-md px-1.5 leading-none active:cursor-grabbing ${
                       a.mute ? 'bg-stone-300 text-stone-600' : a.voice ? 'bg-orange-500 text-white' : 'bg-teal-600 text-white'} ${
                       selectedAudio === a.id ? 'ring-2 ring-accent' : ''} ${m?.moved ? 'opacity-80' : ''}`}
                     style={{ left: x, width: w, bottom: a.voice ? voiceBottom : stripBottom, height: soundH, fontSize: chipText }}>
                  {edgeOf('in')}
                  {edgeOf('out')}
                  {!a.mute && (a.voice ? waves?.voice[a.id] : waves?.strips[a.id]) && (
                    <svg data-wave="strip" className="pointer-events-none absolute inset-0 h-full w-full" viewBox={`0 0 ${(a.voice ? waves!.voice[a.id] : waves!.strips[a.id]).length} 100`}
                         preserveAspectRatio="none" aria-hidden>
                      <path d={wavePath((a.voice ? waves!.voice[a.id] : waves!.strips[a.id]), a.gain)} fill="#fff" fillOpacity={0.35} />
                    </svg>
                  )}
                  <span className="relative shrink-0">{a.mute ? '🔇' : a.voice ? <Icon name="mic" size={Math.round(chipText * 1.2)} /> : a.role === 'voice' ? '🎙' : '♪'}</span>
                  <span className="relative truncate">{label}{a.mute ? ' · muted' : a.gain !== 1 ? ` · ${Math.round(a.gain * 100)}%` : ''}</span>
                </div>
              )
            })}

            {recording?.live && (
              <div className="pointer-events-none absolute flex items-center gap-1.5 overflow-hidden rounded-md bg-rose-600 px-1.5 leading-none text-white"
                   style={{ left: xAt(recording.from), width: Math.max(4, xAt(Math.min(ph, tl.total)) - xAt(recording.from)), bottom: voiceBottom, height: soundH, fontSize: chipText }}>
                <span className="size-2 shrink-0 animate-pulse rounded-full bg-white" aria-hidden />
                <span className="truncate">Recording</span>
              </div>
            )}

            {dropAt != null && (
              <div className="pointer-events-none absolute w-0.5 rounded bg-frost"
                   style={{ top: VIDEO_TOP - 4, bottom: shotsBottom - 4, left: (dropAt < items.length ? geo.left[dropAt] : geo.end + GAP) + PAD - 2 }} />
            )}

            {/* the snapped / approaching target, named */}
            {hl && hlX != null && (
              <div className="pointer-events-none absolute top-0 bottom-0" style={{ left: hlX }}>
                <div className="absolute top-0 bottom-0 w-px" style={{ background: TICK[hl.type], opacity: sn?.snapped ? 0.9 : 0.4 }} />
                <div className={`absolute top-7 -translate-x-1/2 whitespace-nowrap rounded px-1.5 py-0.5 text-[10px] ${sn?.snapped
                  ? 'bg-zinc-100 text-zinc-900' : 'bg-zinc-800 text-zinc-300'}`}>
                  {sn?.snapped ? '⤓ ' : '→ '}{hl.label}
                </div>
              </div>
            )}

            {/* playhead */}
            <div className="pointer-events-none absolute top-0 bottom-0 w-px bg-white" style={{ left: xOf(ph) }}>
              <div className="-ml-[5px] size-[11px] rounded-sm bg-white" />
            </div>
          </div>
        )}
      </div>
      </div>
    </section>
  )
}

// What the editor pass is doing to this shot, drawn on it while Watch it edit
// plays (makeShow.ts): picked up (`aim`) the trim's edge glows, the blade sits
// where it cuts, a shot to delete goes red; used (`done`) the shot flashes.
function ActingMark({ tool, phase, move }: { tool: ShowTool | null; phase?: 'aim' | 'done'; move?: string }) {
  if (phase === 'done') {
    return <div className="pointer-events-none absolute inset-0 z-20 rounded-md ring-2 ring-emerald-300 motion-safe:animate-pulse" />
  }
  const tag = (text: string, cls = 'bg-accent text-zinc-900') => (
    <div className={`pointer-events-none absolute left-1/2 top-1 z-20 -translate-x-1/2 whitespace-nowrap rounded px-1.5 text-[11px] font-medium ${cls}`}>{text}</div>
  )
  switch (tool) {
    case 'trim': {
      const right = move !== 'trim_in'
      return (
        <>
          <div className={`pointer-events-none absolute inset-y-0 z-20 w-1.5 bg-accent motion-safe:animate-pulse ${right ? 'right-0 rounded-r-md' : 'left-0 rounded-l-md'}`} />
          {tag(move === 'extend' ? 'Let it run longer ▸' : right ? 'Trim the end ◂' : '▸ Trim the start')}
        </>
      )
    }
    case 'split':
      return (
        <>
          <div className="pointer-events-none absolute inset-y-0 left-1/3 z-20 w-0.5 bg-accent" />
          <div className="pointer-events-none absolute inset-y-0 left-2/3 z-20 w-0.5 bg-accent" />
          <div className="pointer-events-none absolute inset-y-0 left-1/3 right-1/3 z-10 bg-rose-500/30" />
          {tag('✂ Cut out the middle')}
        </>
      )
    case 'delete':
      return (
        <>
          <div className="pointer-events-none absolute inset-0 z-10 bg-rose-600/45" />
          {tag('✕ Delete', 'bg-rose-500 text-white')}
        </>
      )
    case 'move':
      return <>{tag('Move →')}<div className="pointer-events-none absolute inset-0 z-10 rounded-md ring-2 ring-accent" /></>
    case 'replace':
      return <>{tag('⇄ Replace')}<div className="pointer-events-none absolute inset-0 z-10 rounded-md ring-2 ring-accent" /></>
    default:
      return null
  }
}

function LaneLabel({ icon, style, children }: { icon: IconName; style: React.CSSProperties; children: React.ReactNode }) {
  return (
    <div className="absolute inset-x-0 flex items-center gap-1.5 px-2.5 text-[12px] text-zinc-400" style={style}>
      <Icon name={icon} size={14} className="shrink-0" />{children}
    </div>
  )
}

function Tool({ icon, label, title, onClick, disabled, lit }: { icon: IconName; label: string; title: string; onClick: () => void; disabled?: boolean; lit?: boolean }) {
  return (
    <button type="button" onClick={onClick} title={title} disabled={disabled}
            className={`flex h-7 shrink-0 items-center gap-1.5 rounded-md px-2 text-[13px] transition-colors hover:bg-raised disabled:opacity-35 ${lit
              ? 'bg-accent text-zinc-900 ring-2 ring-accent/40 motion-safe:animate-pulse' : 'text-zinc-200'}`}>
      <Icon name={icon} size={16} />{label}
    </button>
  )
}

function TB({ children, onClick, title, wide }: { children: React.ReactNode; onClick: () => void; title: string; wide?: boolean }) {
  return (
    <button type="button" onClick={onClick} title={title}
            className={`grid h-7 place-items-center rounded-md text-[10px] text-zinc-300 hover:bg-raised hover:text-zinc-100 ${wide ? 'w-8 text-zinc-100' : 'w-7'}`}>
      {children}
    </button>
  )
}
