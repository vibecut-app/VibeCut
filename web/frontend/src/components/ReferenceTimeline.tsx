import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { Session } from '../types'
import { Button, Notice, Progress, cx, inputCls } from '../ui'

// A reference read closely (backend refintel.py, cutgrammar/deepref.py): the
// film plays beside everything that was measured in it, on one clock. Every
// mark is a place to click: it moves the film to its second and shows the
// numbers it rests on. A stretch is marked with Start here / End here (or by
// dragging on the ruler) and saved as one technique with her reason; saved
// techniques are kept apart, each looked for in her own clips and put on the
// edit as one change that Undo takes back. Nothing here asks a model.

type Cam = { kind: string; vx: number; vy: number; speed: number; zoom: number; shake: number }
type Shot = { i: number; t0: number; t1: number; f0: number; f1: number; dur: number; camera: Cam; still?: string
  colour: { mean: string; palette: string[] }; composition: { sits: string }; stepped?: unknown }
type Join = { i: number; t: number; f: number; kind: string; dur: number; out?: Cam; in?: Cam; sound?: Record<string, number | null> }
type Ann = { id: string; category: string; kind: string; name: string; t0: number; t1: number; f0: number; f1: number
  summary: string; evidence: Record<string, unknown>; confidence: number; joins: number[] }
type Line = { t0: number; t1: number; text: string }
type Timeline = {
  source: { duration: number; fps: number; frames: number; width: number; height: number }
  passes: Record<string, string>
  shots: Shot[]; joins: Join[]; annotations: Ann[]
  motion: { hz: number; vx: number[]; vy: number[]; zoom: number[]; subject: number[]; change: number[] }
  audio: { have: boolean; level: number[]; bpm: number | null; beats: number[]; onsets: number[]; events: { kind: string; t: number }[] }
  text: Line[]; text_read: boolean; transcript: Line[]; transcript_read: boolean; transcript_why_not?: string | null
  structure: { sections: { name: string; t0: number; t1: number; intensity: number; shots: number; shot_s: number | null }[]; intensity: number[]; how: string }
  sheets: string[]
}
type Side = { clip: string; name: string; t: number; f: number; window: [number, number]; still?: string | null; camera: Cam }
type Match = { rank: number; score: number; confidence: number; why: string; feasibility: string; stand_in?: string
  transforms: { what: string }[]; source: Side; destination: Side; parts: Record<string, unknown> }
type Found = { candidates: Match[]; stand_ins: Match[]; fallback: string | null; clips_read: number; moments: number }
export type SavedTechnique = {
  id: string; rid: string; name: string; kind: string; category: string; reason: string; read_as: string; confidence: number
  range: { t0: number; t1: number; f0: number; f1: number }
  reference: { title: string | null }
  prerequisites: string[]
  implementation: { does: 'can' | 'near' | 'cannot'; how: string; missing?: string | null; transforms: string[] }
  timing: { seconds: number; shots: number[] }
  audio: { behaviour: string[] }
  narrative: { section: string | null; function: string }
}
type Loaded = { state: 'read' | 'unread'; rid: string; title: string; video?: string; timeline?: Timeline; saved?: SavedTechnique[]
  kinds?: Record<string, { name: string; category: string }> }
type Answer = { answer: string; cites: { t0: number; t1: number; what: string }[]; from: string }

const clock = (t: number) => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, '0')}`
const DOES = { can: ['VibeCut can do this', 'bg-emerald-400/15 text-emerald-200'], near: ['Comes close', 'bg-amber-300/15 text-amber-200'],
  cannot: ['Can’t yet', 'bg-zinc-500/20 text-zinc-300'] } as const
const TONE: Record<string, string> = { cut: '#B8CDE2', motion: '#8FD3B6', sound: '#E7C27D', timing: '#C7B5FF', words: '#F3F5F7', story: '#7595B5' }
const SECTION: Record<string, string> = { opening: '#28394C', build: '#34506B', peak: '#4E7397', breath: '#1D2A38', middle: '#2C4157', ending: '#28394C' }
const ASKS = ['How many cuts are there?', 'Where are the match cuts?', 'When does the music drop?', 'How does it build?', 'What happens at 0:08?']

async function get<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init)
  if (!r.ok) { let d = r.statusText; try { d = (await r.json()).detail ?? d } catch { /* not json */ } throw new Error(d) }
  return r.json()
}
const post = <T,>(url: string, body: unknown) => get<T>(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })

function Track({ label, children, h = 26 }: { label: string; children: React.ReactNode; h?: number }) {
  return (
    <div className="flex items-stretch gap-2">
      <div className="w-[92px] shrink-0 self-center text-right text-[12px] text-zinc-300">{label}</div>
      <div className="relative min-w-0 flex-1 overflow-hidden rounded-[4px] bg-black/30" style={{ height: h }}>{children}</div>
    </div>
  )
}

export function ReferenceTimeline({ rid: first, onClose, onApplied, hasEdit }: {
  rid?: string | null; onClose: () => void; onApplied: (s: Session) => void; hasEdit: boolean
}) {
  const [rid, setRid] = useState<string | null>(first ?? null)
  const [refs, setRefs] = useState<{ rid: string; title: string; duration: number; read: boolean; file: boolean; saved: number }[] | null>(null)
  const [data, setData] = useState<Loaded | null>(null)
  const [job, setJob] = useState<{ stage: string; progress: number } | null>(null)
  const [error, setError] = useState('')
  const [t, setT] = useState(0)
  const [sel, setSel] = useState<[number, number] | null>(null)
  const [mark, setMark] = useState<number | null>(null)
  const [pickA, setPickA] = useState<Ann | null>(null)
  const [tab, setTab] = useState<'found' | 'board' | 'words' | 'ask' | 'saved'>('found')
  const [reason, setReason] = useState('')
  const [kind, setKind] = useState('')
  const [would, setWould] = useState<{ name: string; kind: string; read_as: string; implementation: SavedTechnique['implementation'] } | null>(null)
  const [saved, setSaved] = useState<SavedTechnique[]>([])
  const [found, setFound] = useState<Record<string, Found | 'looking' | string>>({})
  const [q, setQ] = useState('')
  const [talk, setTalk] = useState<{ q: string; a: Answer }[]>([])
  const [busy, setBusy] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const ruler = useRef<HTMLDivElement>(null)
  const drag = useRef<number | null>(null)
  const tl = data?.timeline
  const dur = tl?.source.duration ?? 1

  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onClose])

  useEffect(() => {
    if (rid) return
    get<{ references: NonNullable<typeof refs> }>('/api/refintel/references').then((r) => setRefs(r.references)).catch((e) => setError((e as Error).message))
  }, [rid])

  const load = useCallback(async (id: string) => {
    const d = await get<Loaded>(`/api/refintel/${id}/timeline`)
    setData(d)
    setSaved(d.saved ?? [])
    return d
  }, [])

  useEffect(() => {
    if (!rid) return
    let live = true
    setData(null); setError(''); setSel(null); setPickA(null); setTalk([])
    ;(async () => {
      try {
        const d = await load(rid)
        if (d.state === 'read' || !live) return
        let jb = await post<{ id: string; stage: string; progress: number; error: string | null }>(`/api/refintel/${rid}/read`, {})
        while (live && jb.stage !== 'done' && jb.stage !== 'error') {
          setJob(jb)
          await new Promise((r) => setTimeout(r, 700))
          jb = await get(`/api/refintel/jobs/${jb.id}`)
        }
        if (!live) return
        setJob(null)
        if (jb.stage === 'error') setError(jb.error || 'It could not be read.')
        else await load(rid)
      } catch (e) { if (live) setError((e as Error).message) }
    })()
    return () => { live = false }
  }, [rid, load])

  // the film's own clock drives every track
  useEffect(() => {
    let raf = 0
    const tick = () => { const v = video.current; if (v) setT(v.currentTime); raf = requestAnimationFrame(tick) }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [])

  const seek = useCallback((s: number, play = false) => {
    const v = video.current
    if (!v) return
    v.currentTime = Math.max(0, Math.min(dur - 0.01, s))
    if (play) void v.play().catch(() => {})
  }, [dur])

  // a marked stretch: what saving it would keep, read from the measurements (nothing is saved yet)
  useEffect(() => {
    if (!sel || !rid) { setWould(null); return }
    let live = true
    get<{ would_save: NonNullable<typeof would> }>(`/api/refintel/${rid}/range?a=${sel[0].toFixed(3)}&b=${sel[1].toFixed(3)}`)
      .then((r) => { if (live) setWould(r.would_save) }).catch(() => { if (live) setWould(null) })
    return () => { live = false }
  }, [sel, rid])

  const at = (e: { clientX: number }) => {
    const r = ruler.current!.getBoundingClientRect()
    return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * dur
  }
  const pct = (s: number) => `${(100 * s) / dur}%`
  const here = tl?.shots.find((s) => s.t0 <= t && t < s.t1)
  const motionPath = useMemo(() => {
    if (!tl) return { speed: '', zoom: '' }
    const m = tl.motion
    const n = m.vx.length
    const sp = m.vx.map((x, i) => Math.hypot(x, m.vy[i]))
    const top = Math.max(0.3, ...sp)
    const line = (ys: number[], f: (y: number) => number) => ys.map((y, i) => `${i ? 'L' : 'M'}${((1000 * i) / Math.max(1, n - 1)).toFixed(1)},${f(y).toFixed(1)}`).join('')
    return { speed: line(sp, (y) => 34 - (32 * y) / top), zoom: line(m.zoom, (y) => 18 - Math.max(-16, Math.min(16, 40 * y))) }
  }, [tl])

  const save = async () => {
    if (!sel || !rid) return
    setBusy(true); setError('')
    try {
      const tech = await post<SavedTechnique>('/api/refintel/techniques', { rid, t0: sel[0], t1: sel[1], reason, category: kind || null })
      setSaved((s) => [...s, tech]); setReason(''); setKind(''); setTab('saved')
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  const look = async (tid: string) => {
    setFound((f) => ({ ...f, [tid]: 'looking' }))
    try {
      let jb = await post<{ id: string; stage: string; error: string | null; result: Found | null }>(`/api/refintel/techniques/${tid}/find`, {})
      while (jb.stage !== 'done' && jb.stage !== 'error') { await new Promise((r) => setTimeout(r, 600)); jb = await get(`/api/refintel/find/${jb.id}`) }
      setFound((f) => ({ ...f, [tid]: jb.stage === 'done' && jb.result ? jb.result : (jb.error || 'It could not be looked for.') }))
    } catch (e) { setFound((f) => ({ ...f, [tid]: (e as Error).message })) }
  }
  const put = async (tid: string, m: Match) => {
    setBusy(true); setError('')
    try { onApplied(await post<Session>(`/api/refintel/techniques/${tid}/apply`, { rank: m.rank, stand_in: !!m.stand_in })) }
    catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  const forget = async (tid: string) => {
    await fetch(`/api/refintel/techniques/${tid}`, { method: 'DELETE' })
    setSaved((s) => s.filter((x) => x.id !== tid))
  }
  const ask = async (text: string) => {
    if (!text.trim() || !rid) return
    setQ('')
    try { const a = await post<Answer>(`/api/refintel/${rid}/ask`, { q: text }); setTalk((x) => [...x, { q: text, a }]) }
    catch (e) { setError((e as Error).message) }
  }

  const shell = (body: React.ReactNode) => (
    <div className="fixed inset-0 z-50 flex flex-col bg-[#0C1218] text-zinc-100" role="dialog" aria-label="Reference timeline">
      <div className="flex shrink-0 items-center gap-3 border-b border-line px-5 py-3">
        <div className="min-w-0 flex-1">
          <div className="truncate text-[15px] font-semibold">{data?.title ? `How “${data.title}” is made` : 'Reference timeline'}</div>
          <div className="text-[12px] text-zinc-400">Measured on this computer. Its frames never go into your video.</div>
        </div>
        {rid && !first && <Button size="sm" onClick={() => setRid(null)}>Other references</Button>}
        <Button size="sm" onClick={onClose}>Close</Button>
      </div>
      {error && <div className="px-5 pt-3"><Notice tone="bad">{error}</Notice></div>}
      {body}
    </div>
  )

  if (!rid) return shell(
    <div className="mx-auto w-full max-w-[720px] flex-1 overflow-y-auto p-6">
      <h3 className="text-[15px] font-semibold">Pick a reference to open</h3>
      {refs === null ? <p className="mt-3 text-[13px] text-zinc-300">Loading…</p>
        : refs.length === 0 ? <p className="mt-3 text-[13px] text-zinc-300">No reference has been learnt yet. Use “Borrow a video’s feel…” to learn one from a link or a file, then open it here.</p>
          : <ul className="mt-3 space-y-2">{refs.map((r) => (
              <li key={r.rid} className="flex items-center gap-3 rounded-lg border border-line bg-panel px-4 py-3">
                <span className="min-w-0 flex-1 truncate text-[13px]">{r.title}<span className="block text-[12px] text-zinc-400">
                  {clock(r.duration)} · {r.read ? 'read closely' : 'not read closely yet'}{r.saved ? ` · ${r.saved} technique${r.saved > 1 ? 's' : ''} saved` : ''}{!r.file ? ' · its file has moved' : ''}</span></span>
                <Button size="sm" variant="primary" disabled={!r.file && !r.read} onClick={() => setRid(r.rid)}>Open</Button>
              </li>))}</ul>}
    </div>)

  if (!tl) return shell(
    <div className="grid flex-1 place-items-center p-6">
      <div className="w-[420px] max-w-full text-center">
        <div className="text-[14px]">{job ? ({ reading: 'Reading every frame…', words: 'Reading the words on screen and what is said…', sheets: 'Making the contact sheets…' } as Record<string, string>)[job.stage] ?? 'Looking closely at the cuts…' : error ? 'It could not be opened.' : 'Opening…'}</div>
        {job && <Progress frac={job.progress} className="mt-3" />}
      </div>
    </div>)

  const anns = tl.annotations
  const loud = Math.max(-60, ...tl.audio.level)       // bars are drawn against the film's own loudest second
  return shell(
    <div className="flex min-h-0 flex-1">
      <div className="flex min-w-0 flex-1 flex-col gap-3 overflow-y-auto p-4">
        <div className="flex gap-4">
          <video ref={video} src={data!.video} controls playsInline className="max-h-[38vh] min-w-0 flex-1 rounded-lg bg-black" />
          <div className="w-[250px] shrink-0 rounded-lg border border-line bg-panel p-3 text-[12px] leading-relaxed">
            <div className="font-mono text-[13px] text-zinc-100">{clock(t)} <span className="text-zinc-400">· frame {Math.round(t * tl.source.fps)}</span></div>
            {here && <>
              <div className="mt-2 text-zinc-200">Shot {here.i + 1} of {tl.shots.length} · {here.dur.toFixed(2)} s</div>
              <div className="text-zinc-300">Camera: {here.camera.kind}{here.camera.speed > 0.05 ? `, ${here.camera.speed.toFixed(2)} frame widths a second` : ''}</div>
              <div className="text-zinc-300">Detail sits {here.composition.sits}</div>
              <div className="mt-1 flex gap-1">{here.colour.palette.map((c, i) => <span key={i} title={c} className="h-4 w-7 rounded-[3px]" style={{ background: c }} />)}</div>
            </>}
            <div className="mt-2 text-zinc-400">{tl.shots.length} shots · {tl.joins.length} joins · {anns.length} readings{tl.audio.bpm ? ` · ${Math.round(tl.audio.bpm)} BPM` : ''}</div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={() => { setMark(t); setSel(null) }}>Start here</Button>
          <Button size="sm" disabled={mark === null || Math.abs(t - mark) < 0.2} onClick={() => { if (mark !== null) setSel([Math.min(mark, t), Math.max(mark, t)]) }}>End here</Button>
          {here && <Button size="sm" onClick={() => { setSel([here.t0, here.t1]); setMark(null) }}>This shot</Button>}
          {sel && <Button size="sm" onClick={() => { setSel(null); setMark(null) }}>Clear</Button>}
          <span className="text-[12px] text-zinc-300">{sel ? `Marked ${clock(sel[0])} to ${clock(sel[1])} (frames ${Math.round(sel[0] * tl.source.fps)} to ${Math.round(sel[1] * tl.source.fps)})`
            : mark !== null ? `Starts at ${clock(mark)}. Play on, then press End here.` : 'Mark a stretch to save what it does, or drag along the ruler.'}</span>
        </div>

        <div className="relative flex flex-col gap-1.5">
          <div className="flex items-stretch gap-2">
            <div className="w-[92px] shrink-0 self-center text-right text-[12px] text-zinc-300">Time</div>
            <div ref={ruler} className="relative h-6 min-w-0 flex-1 cursor-pointer select-none rounded-[4px] bg-black/40"
                 onPointerDown={(e) => { (e.target as HTMLElement).setPointerCapture?.(e.pointerId); drag.current = at(e); seek(at(e)) }}
                 onPointerMove={(e) => { if (drag.current !== null && Math.abs(at(e) - drag.current) > 0.15) setSel([Math.min(drag.current, at(e)), Math.max(drag.current, at(e))]) }}
                 onPointerUp={() => { drag.current = null }}>
              {Array.from({ length: Math.floor(dur / (dur > 90 ? 10 : dur > 30 ? 5 : 2)) + 1 }, (_, i) => i * (dur > 90 ? 10 : dur > 30 ? 5 : 2)).map((s) => (
                <span key={s} className="absolute top-0 h-full border-l border-white/15 pl-1 font-mono text-[10px] leading-6 text-zinc-300" style={{ left: pct(s) }}>{clock(s).slice(0, -2)}</span>))}
            </div>
          </div>
          <Track label="How it builds">
            {tl.structure.sections.map((s, i) => (
              <button key={i} type="button" title={`${s.name}: ${s.shots} shots, intensity ${s.intensity.toFixed(2)}`} onClick={() => seek(s.t0)}
                      className="absolute top-0 h-full truncate border-r border-black/40 px-1.5 text-left text-[11px] text-zinc-100"
                      style={{ left: pct(s.t0), width: pct(s.t1 - s.t0), background: SECTION[s.name] ?? '#28394C' }}>{s.name}</button>))}
          </Track>
          <Track label="Shots" h={30}>
            {tl.shots.map((s) => (
              <button key={s.i} type="button" title={`Shot ${s.i + 1} · ${clock(s.t0)} · ${s.dur.toFixed(2)} s · ${s.camera.kind}`} onClick={() => seek(s.t0)}
                      className={cx('absolute top-0 h-full border-r border-black/60', here?.i === s.i && 'outline outline-1 outline-white')}
                      style={{ left: pct(s.t0), width: pct(s.dur), background: s.colour.mean }} />))}
          </Track>
          <Track label="Joins">
            {tl.joins.map((jn) => (
              <button key={jn.i} type="button" title={`${jn.kind} at ${clock(jn.t)} (frame ${jn.f})`} onClick={() => { seek(Math.max(0, jn.t - 1), true) }}
                      className="absolute top-1 h-[18px] -translate-x-1/2 rounded-[3px]"
                      style={{ left: pct(jn.t), width: jn.kind === 'cut' ? 3 : 9, background: jn.kind === 'cut' ? '#7595B5' : '#E7C27D' }} />))}
          </Track>
          <Track label="Camera" h={36}>
            <svg viewBox="0 0 1000 36" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
              <path d={motionPath.speed} fill="none" stroke="#8FD3B6" strokeWidth="1.2" vectorEffect="non-scaling-stroke" />
              <path d={motionPath.zoom} fill="none" stroke="#C7B5FF" strokeWidth="1" vectorEffect="non-scaling-stroke" opacity="0.8" />
            </svg>
          </Track>
          <Track label="Sound" h={36}>
            {tl.audio.have ? <>
              {tl.audio.level.map((db, i) => (
                <span key={i} className="absolute bottom-0 bg-[#E7C27D]/70" style={{ left: pct(i), width: pct(1), height: `${Math.max(6, Math.min(100, 100 - 3.2 * (loud - db)))}%` }} />))}
              {tl.audio.beats.filter((_, i) => i % 4 === 0).map((b, i) => <span key={i} className="absolute top-0 h-1.5 w-px bg-white/50" style={{ left: pct(b) }} />)}
              {tl.audio.events.map((e, i) => (
                <button key={i} type="button" title={`${e.kind.replace('_', ' ')} at ${clock(e.t)}`} onClick={() => seek(Math.max(0, e.t - 1), true)}
                        className="absolute top-0 h-full w-[3px] -translate-x-1/2 bg-white" style={{ left: pct(e.t) }} />))}
            </> : <span className="absolute inset-0 grid place-items-center text-[11px] text-zinc-300">No sound in this file</span>}
          </Track>
          <Track label="Words">
            {tl.text.map((x, i) => <button key={`t${i}`} type="button" title={`On screen: ${x.text}`} onClick={() => seek(x.t0)}
                                           className="absolute top-0 h-1/2 truncate bg-white/25 px-1 text-left text-[10px] leading-[13px]" style={{ left: pct(x.t0), width: pct(x.t1 - x.t0) }}>{x.text}</button>)}
            {tl.transcript.map((x, i) => <button key={`s${i}`} type="button" title={`Said: ${x.text}`} onClick={() => seek(x.t0)}
                                                 className="absolute bottom-0 h-1/2 truncate bg-[#B8CDE2]/30 px-1 text-left text-[10px] leading-[13px]" style={{ left: pct(x.t0), width: pct(x.t1 - x.t0) }}>{x.text}</button>)}
          </Track>
          <Track label="Techniques" h={Math.max(26, 4 + 15 * Math.min(4, new Set(anns.map((a) => a.category)).size))}>
            {anns.map((a) => {
              const row = Object.keys(TONE).filter((c) => anns.some((x) => x.category === c)).indexOf(a.category)
              return (
                <button key={a.id} type="button" title={`${a.name} · ${clock(a.t0)}`} onClick={() => { setPickA(a); setTab('found'); seek(Math.max(0, a.t0 - 0.5), true) }}
                        className={cx('absolute h-[12px] min-w-[5px] rounded-[3px]', pickA?.id === a.id && 'outline outline-1 outline-white')}
                        style={{ left: pct(a.t0), width: pct(Math.max(0.15, a.t1 - a.t0)), top: 3 + 15 * Math.max(0, row), background: TONE[a.category] ?? '#B8CDE2', opacity: 0.45 + 0.55 * a.confidence }} />)
            })}
          </Track>
          {saved.length > 0 && <Track label="Saved">
            {saved.map((s) => <button key={s.id} type="button" title={`${s.name}: ${s.reason || 'no reason given'}`} onClick={() => { setSel([s.range.t0, s.range.t1]); setTab('saved'); seek(s.range.t0, true) }}
                                      className="absolute top-1 h-[18px] min-w-[6px] rounded-[3px] bg-[#F3F5F7]" style={{ left: pct(s.range.t0), width: pct(s.range.t1 - s.range.t0) }} />)}
          </Track>}
          <div className="pointer-events-none absolute inset-y-0 left-[100px] right-0">
            {sel && <div className="absolute inset-y-0 border-x border-[#B8CDE2] bg-[#B8CDE2]/15" style={{ left: pct(sel[0]), width: pct(sel[1] - sel[0]) }} />}
            {mark !== null && !sel && <div className="absolute inset-y-0 w-px bg-[#B8CDE2]" style={{ left: pct(mark) }} />}
            <div className="absolute inset-y-0 w-px bg-white" style={{ left: pct(t) }} />
          </div>
        </div>
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-zinc-300">
          {Object.entries(TONE).filter(([c]) => anns.some((a) => a.category === c)).map(([c, col]) => <span key={c} className="flex items-center gap-1.5"><i className="inline-block size-2.5 rounded-[2px]" style={{ background: col }} />{c}</span>)}
          <span className="flex items-center gap-1.5"><i className="inline-block h-px w-4 bg-[#8FD3B6]" />camera speed</span>
          <span className="flex items-center gap-1.5"><i className="inline-block h-px w-4 bg-[#C7B5FF]" />zoom</span>
        </div>

        {sel && <div className="rounded-lg border border-[#B8CDE2]/50 bg-panel p-4">
          <div className="text-[14px] font-semibold">Save what this stretch does</div>
          <p className="mt-1 text-[13px] text-zinc-200">{would ? <>Read as <b>{would.name}</b>. {would.read_as}</> : 'Reading what was measured here…'}</p>
          {would && <span className={cx('mt-2 inline-block rounded px-1.5 py-0.5 text-[12px]', DOES[would.implementation.does][1])}>{DOES[would.implementation.does][0]}{would.implementation.does !== 'can' && would.implementation.missing ? `: needs ${would.implementation.missing}` : ''}</span>}
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <label className="min-w-[260px] flex-1 text-[12px] text-zinc-200">What do you love about it?
              <input className={cx(inputCls, 'mt-1')} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="the pan never stops, it starts on one street and ends on another" /></label>
            <label className="text-[12px] text-zinc-200">Save it as
              <select className={cx(inputCls, 'mt-1 w-[230px]')} value={kind} onChange={(e) => setKind(e.target.value)}>
                <option value="">what was read ({would?.name ?? '…'})</option>
                {Object.entries(data?.kinds ?? {}).map(([k, v]) => <option key={k} value={k}>{v.name}</option>)}
              </select></label>
            <Button variant="primary" disabled={busy} onClick={() => void save()}>Save this technique</Button>
          </div>
        </div>}
      </div>

      <div className="flex w-[400px] shrink-0 flex-col border-l border-line bg-panel">
        <div className="flex shrink-0 border-b border-line">
          {([['found', `Found (${anns.length})`], ['board', 'Storyboard'], ['words', 'Words'], ['ask', 'Ask'], ['saved', `Saved (${saved.length})`]] as const).map(([k, label]) => (
            <button key={k} type="button" onClick={() => setTab(k)}
                    className={cx('flex-1 px-1 py-2.5 text-[12px]', tab === k ? 'border-b-2 border-[#B8CDE2] text-zinc-100' : 'text-zinc-300 hover:text-zinc-100')}>{label}</button>))}
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-3">
          {tab === 'found' && <ul className="space-y-2">
            {anns.length === 0 && <li className="text-[13px] text-zinc-300">Nothing was read as a named technique. The shots, joins, camera and sound are still on the timeline.</li>}
            {anns.map((a) => (
              <li key={a.id} className={cx('rounded-lg border p-3', pickA?.id === a.id ? 'border-[#B8CDE2] bg-raised' : 'border-line')}>
                <button type="button" className="block w-full text-left" onClick={() => { setPickA(pickA?.id === a.id ? null : a); seek(Math.max(0, a.t0 - 0.5), true) }}>
                  <span className="flex items-center gap-2 text-[13px] font-medium"><i className="inline-block size-2.5 shrink-0 rounded-[2px]" style={{ background: TONE[a.category] }} />
                    <span className="min-w-0 flex-1">{a.name}</span><span className="font-mono text-[12px] text-zinc-300">{clock(a.t0)}</span></span>
                  <span className="mt-1 block text-[12px] leading-snug text-zinc-200">{a.summary}</span>
                </button>
                {pickA?.id === a.id && <div className="mt-2 space-y-2">
                  {a.joins.length > 0 && <img src={`/api/refintel/${rid}/join/${a.joins[0]}`} alt={`The frames either side of the join at ${clock(tl.joins[a.joins[0]].t)}`} className="w-full rounded" />}
                  <div className="text-[12px] text-zinc-300">Frames {a.f0} to {a.f1} · sureness {a.confidence.toFixed(2)} (how far past its limit; the limits are first guesses)</div>
                  <pre className="max-h-[140px] overflow-auto rounded bg-black/40 p-2 font-mono text-[11px] leading-snug text-zinc-200">{JSON.stringify(a.evidence, null, 1)}</pre>
                  <Button size="sm" onClick={() => { setSel([a.t0, a.t1]); setMark(null) }}>Mark this stretch to save it</Button>
                </div>}
              </li>))}
          </ul>}

          {tab === 'board' && <div className="grid grid-cols-3 gap-1.5">
            {tl.shots.map((s) => (
              <button key={s.i} type="button" onClick={() => seek(s.t0, true)} className={cx('relative overflow-hidden rounded border text-left', here?.i === s.i ? 'border-white' : 'border-line')}>
                {s.still ? <img src={`/api/refintel/${rid}/still/${s.still}`} alt={`Shot ${s.i + 1}`} loading="lazy" className="aspect-video w-full object-cover" />
                  : <span className="block aspect-video w-full" style={{ background: s.colour.mean }} />}
                <span className="absolute left-0 top-0 bg-black/70 px-1 font-mono text-[10px]">{s.i + 1} · {clock(s.t0)}</span>
              </button>))}
            {tl.sheets.length > 0 && <a className="col-span-3 mt-2 text-[12px] text-[#B8CDE2] underline" href={`/api/refintel/${rid}/sheet/${tl.sheets[0]}`} target="_blank" rel="noreferrer">Open the contact sheet</a>}
          </div>}

          {tab === 'words' && <div className="space-y-3 text-[13px]">
            <div><div className="mb-1 font-medium">What is said</div>
              {!tl.transcript_read ? <p className="text-zinc-300">Not read: {tl.transcript_why_not || 'speech is heard only on a Mac with the recogniser'}.</p>
                : tl.transcript.length === 0 ? <p className="text-zinc-300">Nobody was heard speaking.</p>
                  : tl.transcript.map((x, i) => <button key={i} type="button" onClick={() => seek(x.t0, true)} className={cx('block w-full rounded px-2 py-1 text-left hover:bg-raised', x.t0 <= t && t < x.t1 && 'bg-raised')}>
                      <span className="mr-2 font-mono text-[12px] text-zinc-300">{clock(x.t0)}</span>{x.text}</button>)}</div>
            <div><div className="mb-1 font-medium">Words on screen</div>
              {!tl.text_read ? <p className="text-zinc-300">Not read on this computer.</p>
                : tl.text.length === 0 ? <p className="text-zinc-300">No words were found on screen.</p>
                  : tl.text.map((x, i) => <button key={i} type="button" onClick={() => seek(x.t0, true)} className="block w-full rounded px-2 py-1 text-left hover:bg-raised">
                      <span className="mr-2 font-mono text-[12px] text-zinc-300">{clock(x.t0)}</span>{x.text}</button>)}</div>
          </div>}

          {tab === 'ask' && <div className="flex h-full flex-col gap-3">
            <p className="text-[12px] text-zinc-300">Answers come only from what was measured, with the seconds they rest on. No AI is asked.</p>
            <div className="flex flex-wrap gap-1.5">{ASKS.map((a) => <button key={a} type="button" onClick={() => void ask(a)} className="rounded-full border border-line px-2.5 py-1 text-[12px] text-zinc-200 hover:bg-raised">{a}</button>)}</div>
            <div className="min-h-0 flex-1 space-y-3">
              {talk.map((x, i) => (
                <div key={i} className="text-[13px]">
                  <div className="font-medium text-zinc-100">{x.q}</div>
                  <div className="mt-1 leading-snug text-zinc-200">{x.a.answer}</div>
                  {x.a.cites.length > 0 && <div className="mt-1.5 flex flex-wrap gap-1">{x.a.cites.map((c, k) => (
                    <button key={k} type="button" onClick={() => seek(c.t0, true)} className="rounded bg-raised px-1.5 py-0.5 font-mono text-[11px] text-[#B8CDE2]">{clock(c.t0)} {c.what}</button>))}</div>}
                </div>))}
            </div>
            <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void ask(q) }}>
              <input className={inputCls} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about this film…" />
              <Button variant="primary" type="submit">Ask</Button>
            </form>
          </div>}

          {tab === 'saved' && <ul className="space-y-3">
            {saved.length === 0 && <li className="text-[13px] text-zinc-300">Nothing saved from this film yet. Mark a stretch and save what it does. Each one is kept by itself.</li>}
            {saved.map((s) => {
              const f = found[s.id]
              const res = typeof f === 'object' ? f : null
              return (
                <li key={s.id} className="rounded-lg border border-line p-3">
                  <div className="flex items-start gap-2">
                    <button type="button" className="min-w-0 flex-1 text-left" onClick={() => { setSel([s.range.t0, s.range.t1]); seek(s.range.t0, true) }}>
                      <span className="block text-[13px] font-medium">{s.name}</span>
                      <span className="block font-mono text-[12px] text-zinc-300">{clock(s.range.t0)} to {clock(s.range.t1)}</span>
                    </button>
                    <span className={cx('shrink-0 rounded px-1.5 py-0.5 text-[11px]', DOES[s.implementation.does][1])}>{DOES[s.implementation.does][0]}</span>
                  </div>
                  {s.reason && <p className="mt-1.5 text-[12px] text-zinc-100">You: “{s.reason}”</p>}
                  <p className="mt-1 text-[12px] leading-snug text-zinc-300">Needs: {s.prerequisites.join('; ')}.</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {f !== 'looking' && <Button size="sm" variant="primary" onClick={() => void look(s.id)}>{res ? 'Look again' : 'Find it in my footage'}</Button>}
                    <Button size="sm" onClick={() => void forget(s.id)}>Remove</Button>
                  </div>
                  {f === 'looking' && <p className="mt-2 text-[12px] text-zinc-100">Looking through your clips. The first time takes a few seconds a clip.</p>}
                  {typeof f === 'string' && f !== 'looking' && <Notice tone="bad" className="mt-2">{f}</Notice>}
                  {res && <div className="mt-2 space-y-2">
                    <div className="text-[12px] text-zinc-300">{res.clips_read} clips read, {res.moments} places a cut could go.</div>
                    {res.fallback && <Notice className="text-[12px]">{res.fallback}</Notice>}
                    {res.stand_ins.length > 0 && <div className="text-[12px] text-zinc-200">The nearest thing your clips can do:</div>}
                    {[...res.candidates, ...res.stand_ins].map((m) => (
                      <div key={`${m.stand_in ? 's' : 'c'}${m.rank}`} className="rounded border border-line bg-black/20 p-2">
                        <div className="flex items-center gap-1.5">
                          {[m.source, m.destination].map((sd, k) => (
                            <figure key={k} className="min-w-0 flex-1">
                              {sd.still ? <img src={`/api/refintel/footage/${sd.still}`} alt={`${sd.name} at ${sd.t.toFixed(2)} s`} className="aspect-video w-full rounded object-cover" /> : <span className="block aspect-video w-full rounded bg-black/40" />}
                              <figcaption className="mt-0.5 truncate font-mono text-[10px] text-zinc-300">{k ? 'in' : 'out'} · {sd.name.replace(/\.[a-z0-9]+$/i, '')} @ {sd.t.toFixed(2)} s</figcaption>
                            </figure>))}
                        </div>
                        <div className="mt-1.5 flex items-center gap-2 text-[12px]"><b>#{m.rank}</b><span className="font-mono text-zinc-300">match {m.score.toFixed(2)} · sureness {m.confidence.toFixed(2)}</span><span className="text-zinc-300">{m.feasibility}</span></div>
                        <p className="mt-1 text-[12px] leading-snug text-zinc-200">{m.why}</p>
                        {m.transforms.length > 0 && <p className="mt-1 text-[12px] text-zinc-300">Changes: {m.transforms.map((x) => x.what).join('; ')}.</p>}
                        <Button size="sm" className="mt-2" disabled={busy || !hasEdit} onClick={() => void put(s.id, m)}>{hasEdit ? 'Put it in my edit' : 'Make a video first'}</Button>
                      </div>))}
                  </div>}
                </li>)
            })}
          </ul>}
        </div>
      </div>
    </div>)
}
