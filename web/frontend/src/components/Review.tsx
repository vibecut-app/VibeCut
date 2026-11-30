import { useEffect, useRef, useState } from 'react'
import { api, type ReviewData, type ReviewNote } from '../api'
import { Button, cx, inputCls, Spinner } from '../ui'
import { HoldToRecord } from './Voiceover'

// The review pass (backend review.py): watch the video once and say what
// should change. The video keeps playing; a note is about what was on
// screen when she began to speak or type, and holds on to that shot however
// the edit moves afterwards. Nothing changes until she applies the queue.

const cents = (d: number) => d < 0.01 ? 'under 1¢' : d < 1 ? `${Math.round(d * 100)}¢` : `$${d.toFixed(2)}`
const clock = (s: number) => { const t = Math.max(0, Math.floor(s)); return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}` }
const SCOPES: [string, string][] = [['shot', 'This shot'], ['previous', 'The one before'], ['next', 'The one after'], ['scene', 'This part'], ['video', 'The whole video']]
const DONE: Record<string, string> = { applied: 'Done', skipped: 'Skipped', kept: 'Kept as a note', failed: 'Didn’t work' }

export function Review({ locale, getTime, onSeek, onQuiet, onChanged, onClose, note }: {
  locale: string
  getTime: () => number                 // the playhead, in edit seconds
  onSeek: (t: number) => void
  onQuiet: (q: boolean) => void         // the video's own sound low while she talks
  onChanged: () => Promise<void>        // the edit changed: read the session again
  onClose: () => void
  note: (m: string) => void
}) {
  const [d, setD] = useState<ReviewData | null>(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null)
  const began = useRef<number | null>(null)     // when she began typing this note

  useEffect(() => {
    api.reviewStart().then(setD, (e) => { note((e as Error).message); onClose() })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // while the queue is being applied: watch it go, then read the edit again
  const running = d?.review?.job?.state === 'running'
  useEffect(() => {
    if (!running) return
    const t = window.setInterval(async () => {
      try {
        const r = await api.review()
        setD(r)
        if (r.review?.job?.state !== 'running') await onChanged()
      } catch { /* the next tick tries again */ }
    }, 900)
    return () => window.clearInterval(t)
  }, [running]) // eslint-disable-line react-hooks/exhaustive-deps

  const run = async (f: () => Promise<ReviewData>) => {
    setBusy(true)
    try { setD(await f()) } catch (e) { note((e as Error).message) } finally { setBusy(false) }
  }

  const add = async () => {
    const said = text.trim()
    if (!said) return
    const t0 = began.current ?? getTime()
    began.current = null
    setText('')
    await run(() => api.reviewNote({ text: said, t0, t1: getTime() }))
  }

  const notes = d?.review?.notes ?? []
  const queued = notes.filter((n) => n.state === 'queued')
  const live = queued.filter((n) => !n.gone)
  const p = d?.price
  const job = d?.review?.job

  return (
    <section className="mt-3 w-full max-w-[1100px] rounded-2xl border border-line bg-panel px-4 py-3" aria-label="Watch and say what should change">
      <div className="flex flex-wrap items-center gap-3">
        {d?.can_hear ? (
          <HoldToRecord compact canHear label="Hold to say it" busyLabel="Writing it down…" refused="Type your note instead."
                        record={{ locale, onStart: () => { onQuiet(true); return getTime() }, onStop: () => onQuiet(false), onDone: () => {} }}
                        send={async (blob, at) => { setD(await api.reviewVoice(blob, at, getTime(), locale)) }} />
        ) : d && <span className="text-[12px] text-muted">Saying notes aloud needs macOS 26 on this computer.</span>}
        <input value={text} disabled={running}
               onChange={(e) => { if (!text && e.target.value) began.current = getTime(); if (!e.target.value) began.current = null; setText(e.target.value) }}
               onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void add() } e.stopPropagation() }}
               placeholder="Or type what should change, and press Enter. The video keeps playing."
               aria-label="A note about what is on screen now"
               className={cx(inputCls, 'min-w-[14rem] flex-1 font-serif text-[15px]')} />
        <Button variant="ghost" size="md" disabled={busy || running}
                onClick={async () => { try { await api.reviewDone() } catch { /* closing anyway */ } onClose() }}>
          {queued.length ? 'Stop for now' : 'Done'}
        </Button>
      </div>
      <p className="mt-1.5 text-[11px] text-muted">
        A note is about what was on screen when you started. Say “that last shot”, “this part”, “the ending” or “the whole thing” to point it elsewhere.
        What you say here is written down and the recording thrown away; it is never in the video.
      </p>

      {notes.length > 0 && (
        <ol className="mt-3 max-h-[34vh] space-y-1.5 overflow-y-auto pr-1">
          {notes.map((n) => <Row key={n.id} n={n} busy={busy || running} editing={editing} setEditing={setEditing} onSeek={onSeek} run={run} />)}
        </ol>
      )}

      {running && job && (
        <p className="mt-3 flex items-center gap-2 font-serif text-[15px] text-zinc-200">
          <Spinner className="size-4" /> Making the changes: {job.done} of {job.total}{job.spent > 0 ? ` · ${cents(job.spent)} so far` : ''}
        </p>
      )}
      {!running && queued.length > 0 && p && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {p.ai > 0 && p.provider ? <>
            <Button variant="primary" size="md" disabled={busy || !live.length} onClick={() => run(() => api.reviewApply(p.usd[1]))}>
              Make {live.length === 1 ? 'this change' : `these ${live.length} changes`} · {cents(p.usd[0])}–{cents(p.usd[1])}
            </Button>
            {p.free > 0 && <Button variant="secondary" size="md" disabled={busy} onClick={() => run(() => api.reviewApply(null))}>Only the {p.free} that {p.free === 1 ? 'is' : 'are'} free</Button>}
            <span className="text-[12px] text-muted">{p.ai} of them {p.ai === 1 ? 'is' : 'are'} read by AI ({p.model}), about {cents(p.per[1])} each at most. Nothing is sent until you press.</span>
          </> : <>
            <Button variant="primary" size="md" disabled={busy || !live.length} onClick={() => run(() => api.reviewApply(null))}>
              {p.free > 0 ? `Make ${p.free === 1 ? 'the change' : `the ${p.free} changes`} I can` : 'Keep them as notes'}
            </Button>
            {p.ai > 0 && <span className="text-[12px] text-muted">
              {p.ai} of them need{p.ai === 1 ? 's' : ''} AI to read {p.ai === 1 ? 'it' : 'them'}, and AI is off. {p.ai === 1 ? 'It stays' : 'They stay'} here as {p.ai === 1 ? 'a note' : 'notes'}: click one to go to its moment.
            </span>}
          </>}
        </div>
      )}
      {!running && job?.state === 'done' && !queued.length && (
        <p className="mt-3 font-serif text-[15px] text-zinc-200">
          {notes.filter((n) => n.state === 'applied').length} of {notes.length} done{job.spent > 0 ? `, for ${cents(job.spent)}` : ''}. Each is its own step in History, so each can be undone on its own.
        </p>
      )}
    </section>
  )
}

function Row({ n, busy, editing, setEditing, onSeek, run }: {
  n: ReviewNote; busy: boolean
  editing: { id: string; text: string } | null; setEditing: (e: { id: string; text: string } | null) => void
  onSeek: (t: number) => void; run: (f: () => Promise<ReviewData>) => Promise<void>
}) {
  const open = n.state === 'queued'
  const mine = editing?.id === n.id ? editing : null
  const save = async () => {
    if (!mine) return
    const t = mine.text.trim()
    setEditing(null)
    if (t && t !== n.text) await run(() => api.reviewEdit(n.id, { text: t }))
  }
  return (
    <li className={cx('rounded-xl border px-3 py-2', open ? 'border-line' : 'border-line/60 opacity-80')}>
      <div className="flex items-baseline gap-2">
        <button type="button" onClick={() => onSeek(n.at ?? n.at0)} title="Go to that moment"
                className="shrink-0 rounded-md bg-raised px-1.5 py-px text-[12px] tabular-nums text-zinc-100 hover:bg-zinc-700">{clock(n.at ?? n.at0)}</button>
        {mine ? (
          <input autoFocus value={mine.text} onChange={(e) => setEditing({ id: n.id, text: e.target.value })}
                 onBlur={save} onKeyDown={(e) => { if (e.key === 'Enter') void save(); if (e.key === 'Escape') setEditing(null); e.stopPropagation() }}
                 className={cx(inputCls, 'min-w-0 flex-1 py-1 font-serif text-[15px]')} />
        ) : (
          <button type="button" disabled={!open || busy} onClick={() => setEditing({ id: n.id, text: n.text })} title={open ? 'Change the words' : undefined}
                  className="min-w-0 flex-1 text-left font-serif text-[15px] leading-snug text-zinc-100 disabled:cursor-default">“{n.text}”</button>
        )}
        {open && n.by && <span className="shrink-0 rounded-full border border-line px-1.5 py-px text-[10px] uppercase tracking-wider text-muted">{n.by === 'ai' ? 'AI' : 'free'}</span>}
        {!open && <span className={cx('shrink-0 text-[11px]', n.state === 'applied' ? 'text-emerald-300' : 'text-amber-200')}>{DONE[n.state]}</span>}
        {open && <button type="button" disabled={busy} aria-label="Remove this note" onClick={() => run(() => api.reviewDrop(n.id))}
                         className="shrink-0 text-[12px] text-muted hover:text-rose-300">Remove</button>}
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px] text-zinc-400">
        {n.gone ? <span className="text-amber-200">Its shot isn’t in the video any more.</span> : <span>About: {n.label}, because {n.why}.</span>}
        {open && !n.gone && n.unsure === 'previous' && (
          <button type="button" disabled={busy} className="underline hover:text-zinc-200" onClick={() => run(() => api.reviewEdit(n.id, { scope: 'previous' }))}>
            Or the shot before? You spoke just as it changed.
          </button>
        )}
        {open && !n.gone && (
          <select aria-label="What this note is about" disabled={busy} value="" onChange={(e) => { const v = e.target.value; if (v) void run(() => api.reviewEdit(n.id, { scope: v })) }}
                  className="rounded-md border border-line bg-panel px-1 py-px text-[11px] text-zinc-300">
            <option value="">Point it elsewhere…</option>
            {SCOPES.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
        )}
      </div>
      {!open && (n.reply || n.reason) && <p className="mt-1 text-[12px] leading-snug text-zinc-300">{n.state === 'applied' ? n.reply : n.reason}{n.state !== 'applied' && n.reply ? ` “${n.reply}”` : ''}</p>}
    </li>
  )
}
