import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { ExportJob, ShipCheckState, ShipNote } from '../types'

// The check of the file an export wrote (backend shipcheck.py): the file is
// read once and held against what the export was meant to be. What it finds
// is a short list in plain words, each with its time and the numbers behind
// it; a click plays that moment of the exported file itself, not the
// preview. It only reports. The one thing it offers to do is export again,
// and only when the file came out wrong where the edit is fine.

const KIND: Record<ShipNote['kind'], string> = { picture: 'Picture', sound: 'Sound', words: 'Words', missing: 'Missing' }

export function ShipCheck({ job, after, onAgain }: {
  job: ExportJob
  /** the export this one was made again for, so the report can say whether it's right now */
  after?: string | null
  /** export the same edit again (the dialog runs it) */
  onAgain?: () => void
}) {
  const [state, setState] = useState<ShipCheckState | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const [at, setAt] = useState<number | null>(null)
  const [showAll, setShowAll] = useState(false)
  const video = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    let live = true
    setState(null); setFailed(null); setAt(null)
    const poll = async () => {
      try {
        let s = await api.exportCheck(job.id, after)
        while (live && s.stage === 'checking') {
          setState(s)
          await new Promise((r) => setTimeout(r, 500))
          s = await api.exportChecked(job.id)
        }
        if (live) setState(s)
      } catch (e) { if (live) setFailed((e as Error).message) }
    }
    poll()
    return () => { live = false }
  }, [job.id, after])

  // play the file itself from just before the moment, for a few seconds
  const jump = (i: number, n: ShipNote) => {
    setAt(i)
    const from = Math.max(0, n.t - 1)
    const play = () => {
      const v = video.current
      if (!v) return
      v.currentTime = from
      v.play().catch(() => {})
    }
    // the player is drawn on the first click; give it a frame to exist
    if (video.current) play(); else requestAnimationFrame(() => requestAnimationFrame(play))
  }

  if (failed) return <p className="mt-2 text-[11px] text-muted">The file couldn’t be checked: {failed}</p>
  if (!state || state.stage === 'checking') {
    return <p className="mt-2 text-[11px] text-muted" role="status">Checking the file that was saved…</p>
  }
  if (state.stage === 'error' || !state.report) {
    return <p className="mt-2 text-[11px] text-amber-200">The file couldn’t be checked: {state.error ?? 'unknown error'}</p>
  }
  const rep = state.report
  const clean = rep.notes.length === 0
  return (
    <div className="mt-3 rounded-lg border border-line px-2.5 py-2 text-[12px]" aria-label="Check of the saved file">
      <p className="flex items-baseline gap-1.5 leading-snug text-zinc-100">
        <span className={`shrink-0 rounded px-1 text-[10px] font-semibold uppercase tracking-wider ${clean ? 'bg-emerald-400/15 text-emerald-200' : rep.verdict === 'bad' ? 'bg-rose-400/15 text-rose-200' : 'bg-amber-300/15 text-amber-200'}`}>
          {clean ? 'Checked' : 'Check'}</span>
        <span>{rep.headline}</span>
      </p>
      {rep.again && <p className={`mt-1.5 leading-snug ${rep.again.fixed ? 'text-emerald-200' : 'text-amber-200'}`}>{rep.again.line}</p>}
      {at !== null && (
        <video ref={video} src={`/api/export/${job.id}/file`} controls playsInline preload="metadata"
               className="mt-2 max-h-48 w-full rounded-md bg-black" aria-label="The saved file at this moment" />
      )}
      {rep.notes.length > 0 && <ol className="mt-2 space-y-1">
        {rep.notes.map((n, i) => (
          <li key={`${n.check}-${n.t}-${i}`}>
            <button type="button" onClick={() => jump(i, n)} aria-pressed={at === i} title="Play this moment of the saved file"
                    className={`flex w-full gap-2 rounded-md px-1.5 py-1.5 text-left hover:bg-raised ${at === i ? 'bg-raised' : ''}`}>
              <span className={`mt-px shrink-0 self-start rounded px-1 font-mono text-[11px] tabular-nums ${n.verdict === 'bad' ? 'bg-rose-400/15 text-rose-200' : 'bg-amber-300/15 text-amber-200'}`}>{n.at}</span>
              <span className="min-w-0">
                <span className="block text-zinc-100"><span className="text-muted">{KIND[n.kind]} · </span>{n.title}</span>
                {n.lines.map((l) => <span key={l} className="mt-0.5 block leading-snug text-zinc-300">{l}</span>)}
                {n.helps.map((h) => <span key={h} className="mt-0.5 block text-[11px] leading-snug text-muted">Usually helps: {h}</span>)}
              </span>
            </button>
          </li>
        ))}
      </ol>}
      {rep.repair.can && onAgain && (
        <div className="mt-2 rounded-md bg-amber-500/10 px-2 py-1.5">
          <p className="text-[11px] leading-snug text-amber-100">{rep.repair.why}</p>
          <button type="button" onClick={onAgain}
                  className="mt-1.5 rounded-md border border-amber-300/40 px-2.5 py-1 text-[12px] text-amber-100 hover:bg-amber-300/10">Export it again</button>
        </div>
      )}
      {rep.left.length > 0 && <div className="mt-2 text-[11px] leading-snug text-muted">
        {rep.left.map((l) => <p key={l}>{l}</p>)}
      </div>}
      {rep.unchecked.length > 0 && <div className="mt-2 border-t border-line pt-1.5 text-[11px] leading-snug text-muted">
        <p className="text-zinc-400">Not checked</p>
        {rep.unchecked.map((u) => <p key={u.key + u.label}>{u.label}</p>)}
      </div>}
      <button type="button" onClick={() => setShowAll((v) => !v)} aria-expanded={showAll}
              className="mt-1.5 text-[11px] text-accent hover:underline">
        {showAll ? 'Hide what was checked' : `What was checked (${rep.checked.length})`}</button>
      {showAll && <ul className="mt-1 space-y-0.5 text-[11px] leading-snug text-zinc-400">
        {rep.checked.map((c) => <li key={c.key + c.label}>{c.label}</li>)}
        <li className="pt-1 text-zinc-500">{rep.priors}</li>
      </ul>}
    </div>
  )
}
