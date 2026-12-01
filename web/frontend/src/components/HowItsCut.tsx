import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { ReelTechniques, Session, TechniqueRow } from '../types'

// How a learnt reel is cut (backend techniques.py): the techniques read from
// it, each with where it shows in the reel (a click plays the reel there),
// what editors use it for, and what VibeCut can do about it: do it, come
// close, or not yet, with what is missing said. A technique it can place is
// shown with where it would go in *her* video, chosen from her own shots,
// and ticked ones land as one change that Undo takes back. What the rules
// couldn't read is listed as not read, never as absent.

const clock = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`
const DOES = {
  can: ['VibeCut can do this', 'bg-emerald-400/15 text-emerald-200'],
  near: ['Comes close', 'bg-amber-300/15 text-amber-200'],
  cannot: ['Can’t yet', 'bg-zinc-500/20 text-zinc-300'],
} as const

export function HowItsCut({ rid, onApplied }: { rid: string; onApplied: (s: Session) => void }) {
  const [got, setGot] = useState<ReelTechniques | null>(null)
  const [on, setOn] = useState<Record<string, boolean>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [playing, setPlaying] = useState(false)
  const [more, setMore] = useState(false)
  const video = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    let live = true
    const load = async () => {
      try {
        let g = await api.refTechniques(rid)
        while (live && g.state === 'reading') {
          setGot(g)
          await new Promise((r) => setTimeout(r, 1500))
          g = await api.refTechniques(rid)
        }
        if (live) { setGot(g); setOn(Object.fromEntries(g.rows.filter((r) => r.can_place && r.sure).map((r) => [r.id, true]))) }
      } catch (e) { if (live) setError((e as Error).message) }
    }
    load()
    return () => { live = false }
  }, [rid, busy])

  const readNow = async () => {
    setError('')
    try { setGot(await api.refTechniquesRead(rid)); setBusy((b) => !b) } catch (e) { setError((e as Error).message) }
  }
  const play = (t: number) => {
    setPlaying(true)
    const go = () => { const v = video.current; if (v) { v.currentTime = Math.max(0, t - 0.5); v.play().catch(() => {}) } }
    if (video.current) go(); else requestAnimationFrame(() => requestAnimationFrame(go))
  }
  const picked = (got?.rows ?? []).filter((r) => r.can_place && on[r.id]).map((r) => r.id)
  const apply = async () => {
    setError('')
    try { onApplied(await api.refTechniquesApply(rid, picked)) } catch (e) { setError((e as Error).message) }
  }

  if (!got) return null
  return (
    <section className="rounded-xl border border-line px-3 py-2.5" aria-label="How it's cut">
      <h3 className="font-serif text-[16px] text-zinc-100">How it’s cut</h3>
      {got.state === 'unread' && <div className="mt-1 text-[12px] text-zinc-300">
        <p>This reel was learnt before VibeCut read how a video is cut, shot by shot.</p>
        <button type="button" onClick={readNow} className="mt-1.5 rounded-md border border-line px-2.5 py-1 text-zinc-100 hover:bg-raised">Read how it’s cut</button>
      </div>}
      {got.state === 'reading' && <p className="mt-1 text-[12px] text-muted" role="status">Reading it shot by shot…</p>}
      {got.state === 'error' && <p className="mt-1 text-[12px] text-amber-200">It couldn’t be read: {got.error}</p>}
      {got.state === 'read' && <>
        <p className="mt-0.5 text-[11px] leading-snug text-muted">
          What its editor did, read from the video by rules on this computer. Nothing of the reel is copied: a technique goes where your own shots call for it.</p>
        {playing && <video ref={video} src={`/api/references/${rid}/video`} controls playsInline preload="metadata"
                           className="mt-2 max-h-44 w-full rounded-md bg-black" aria-label="The reel at this moment" />}
        {got.rows.length === 0 && <p className="mt-2 text-[12px] text-zinc-300">None of the techniques the rules can read were found in it.</p>}
        <ul className="mt-2 space-y-2">
          {got.rows.map((r) => <Row key={r.id} r={r} on={!!on[r.id]} onToggle={(v) => setOn({ ...on, [r.id]: v })} onPlay={play} />)}
        </ul>
        {error && <p className="mt-2 text-[12px] text-amber-200">{error}</p>}
        {got.rows.some((r) => r.can_place) && (
          <div className="mt-2 flex items-center gap-3">
            <p className="min-w-0 flex-1 text-[11px] text-muted">One change in your edit history; Undo takes all of it back.</p>
            <button type="button" disabled={!picked.length} onClick={apply}
                    className="rounded-lg bg-accent px-3 py-1.5 text-[12px] font-semibold text-accent-ink disabled:opacity-30">
              {picked.length ? `Use ${picked.length === 1 ? 'it' : `these ${picked.length}`} on my video` : 'Tick one to use'}</button>
          </div>
        )}
        {(got.not_read?.length ?? 0) > 0 && <>
          <button type="button" onClick={() => setMore((m) => !m)} aria-expanded={more} className="mt-2 text-[11px] text-accent hover:underline">
            {more ? 'Hide what wasn’t read' : `Not read from this reel (${got.not_read!.length})`}</button>
          {more && <NotRead rows={got.not_read!} />}
        </>}
      </>}
    </section>
  )
}

function Row({ r, on, onToggle, onPlay }: { r: TechniqueRow; on: boolean; onToggle: (v: boolean) => void; onPlay: (t: number) => void }) {
  const [label, tone] = DOES[r.does]
  return (
    <li className="rounded-lg border border-line px-2.5 py-2 text-[12px]">
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
        <span className="text-[13px] text-zinc-100">{r.name}</span>
        <span className={`rounded px-1 text-[10px] font-semibold uppercase tracking-wider ${tone}`}>{label}</span>
      </div>
      <p className="mt-0.5 leading-snug text-zinc-300">{r.sure ? 'In the reel: ' : 'Looks like, in the reel: '}{r.note}.
        {!r.sure && r.agree != null && <span className="text-muted"> (This rule agrees with editors {Math.round(r.agree * 100)}% of the time.)</span>}</p>
      {r.at.some((a) => a.d > 0 && a.shots.length > 0) && (
        <p className="mt-1 flex flex-wrap items-center gap-1 text-[11px] text-muted">In the reel at
          {r.at.filter((a) => a.shots.length > 0).slice(0, 6).map((a) => (
            <button key={a.t} type="button" onClick={() => onPlay(a.t)} title="Play the reel here"
                    className="rounded bg-raised px-1 font-mono tabular-nums text-zinc-200 hover:bg-zinc-700">{clock(a.t)}</button>))}
          {r.n > 6 && <span>and {r.n - 6} more</span>}
        </p>
      )}
      <p className="mt-1 leading-snug text-zinc-400">{r.purpose}{r.where ? ` ${r.where}` : ''}</p>
      <p className="mt-1 leading-snug text-zinc-300">
        {r.does === 'can' ? r.how : r.does === 'near' ? `Instead: ${r.instead}` : `Missing: ${r.missing}.`}</p>
      {r.yours && <p className="mt-1 leading-snug text-emerald-200/90">Your video already has it: {r.yours}.</p>}
      {r.can_place ? (
        <label className="mt-1.5 flex items-start gap-2 text-zinc-100">
          <input type="checkbox" checked={on} onChange={(e) => onToggle(e.target.checked)} className="mt-0.5 accent-[#1f5f8b]" />
          <span>In your video it would go at {r.places.slice(0, 6).map(clock).join(', ')}{r.places.length > 6 ? ` and ${r.places.length - 6} more` : ''}
            <span className="block text-[11px] text-muted">chosen from your own shots, not from the reel’s timing</span></span>
        </label>
      ) : r.why && <p className="mt-1 leading-snug text-muted">In your video: {r.why}</p>}
    </li>
  )
}

function NotRead({ rows }: { rows: { id: string; name: string; why: string }[] }) {
  // one line per reason, with the techniques it holds back
  const by = new Map<string, string[]>()
  for (const r of rows) by.set(r.why, [...(by.get(r.why) ?? []), r.name])
  return (
    <ul className="mt-1 space-y-1 text-[11px] leading-snug text-muted">
      {[...by.entries()].map(([why, ids]) => <li key={why}><span className="text-zinc-400">{ids.join(', ')}</span>: {why}.</li>)}
    </ul>
  )
}
