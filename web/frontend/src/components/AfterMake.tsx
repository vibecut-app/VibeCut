import { useEffect, useRef, useState } from 'react'
import { api, type PostAnswer, type QuickAction, type QuickSaid } from '../api'
import { track } from '../analytics'
import type { Session } from '../types'
import { Button, cx, inputCls, Spinner } from '../ui'
import { POST_ANSWERS, QUICK } from '../firstRun'

// Under a made video (the beta's first run): one tap on what is wrong with
// it, and one question once it has been watched.
//
// A quick edit is the app's own rules reading the edit and landing ops as one
// turn (backend quick.py): what it did is said in words with Undo beside it.
// When a rule has nothing to change it says so; the same wish can then go to
// AI Edit as a sentence, which is only offered when someone answers there and
// never sent from here: the chat shows its price before anything is sent.
//
// "Would you actually post this?" appears after enough of the video has
// played, never over it, and only until it is answered for this cut.




export function QuickEdits({ onSession, onUndo, canAsk, onAsk, note }: {
  onSession: (s: Session, undoable: boolean) => void
  onUndo: (turn: number) => void
  canAsk: boolean                       // someone answers in AI Edit (a key and the switch)
  onAsk: (sentence: string) => void     // put the sentence in the chat box; the creator sends it, seeing its price
  note: (text: string) => void
}) {
  const [busy, setBusy] = useState<QuickAction | null>(null)
  const [said, setSaid] = useState<(QuickSaid & { turn: number | null }) | null>(null)
  const tap = async (action: QuickAction, sure = false) => {
    if (busy) return
    setBusy(action); setSaid(null)
    try {
      const r = await api.quick(action, sure)
      const { quick, ...s } = r
      onSession(s as Session, false)
      setSaid({ ...quick, turn: quick.changed ? (s.turns.at(-1)?.id ?? null) : null })
    } catch (e) {
      note((e as Error).message)
      track('action_failed', { what: 'quick_edit', status: (e as { status?: number }).status ?? 0 })
    } finally { setBusy(null) }
  }
  return (
    <section aria-label="Quick edits" className="w-full shrink-0 border-t border-line bg-panel px-4 py-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="mr-1 text-[13px] font-medium text-zinc-200">Not quite right?</span>
        {QUICK.map((q) => (
          <button key={q.id} type="button" disabled={!!busy} onClick={() => tap(q.id)}
                  className={cx('flex h-8 items-center gap-1.5 rounded-full border border-line px-3 text-[13px] text-zinc-100 transition-colors hover:border-accent hover:bg-raised disabled:opacity-60',
                    busy === q.id && 'border-accent')}>
            {busy === q.id && <Spinner />}{q.label}
          </button>
        ))}
      </div>
      {said && (
        <p role="status" className="mt-2 text-[13px] leading-snug text-zinc-200">
          <span className="font-medium text-zinc-50">{said.label}:</span> {said.turn != null ? said.said.replace(/ Undo puts it back\.$/, '') : said.said}
          {said.turn != null && (
            <> <button type="button" className="font-medium text-accent hover:underline"
                       onClick={() => { onUndo(said.turn!); setSaid(null) }}>Undo</button></>
          )}
          {said.confirm && (
            <> <button type="button" className="font-medium text-accent hover:underline" onClick={() => tap(said.action, true)}>Replace it</button>
              {' '}<button type="button" className="text-zinc-300 hover:text-zinc-50 hover:underline" onClick={() => setSaid(null)}>Keep my cut</button></>
          )}
          {!said.changed && said.ask && (canAsk
            ? <> <button type="button" className="font-medium text-accent hover:underline" onClick={() => { onAsk(said.ask!); setSaid(null) }}>Ask AI Edit instead</button></>
            : <> AI Edit could try it in words, but AI is off on this copy.</>)}
        </p>
      )}
    </section>
  )
}

export function WouldPost({ verdict, ready, onSession, note }: {
  verdict: Session['verdict']; ready: boolean
  onSession: (s: Session) => void; note: (text: string) => void
}) {
  const [picked, setPicked] = useState<PostAnswer | null>(null)
  const [why, setWhy] = useState('')
  const [busy, setBusy] = useState(false)
  const [later, setLater] = useState(false)
  const [thanks, setThanks] = useState(false)
  const asked = useRef(false)
  const show = ready && !verdict && !later
  useEffect(() => {
    if (show && !asked.current) { asked.current = true; track('feedback_asked', { where: 'preview' }) }
  }, [show])
  // a new cut is a new question
  useEffect(() => { if (!verdict) { setThanks(false); setPicked(null); setWhy('') } }, [verdict])
  if (thanks && verdict) {
    return <p role="status" className="w-full shrink-0 border-t border-line bg-panel px-4 py-2.5 text-[13px] text-zinc-200">Thanks, noted.</p>
  }
  if (!show) return null
  const send = async () => {
    if (!picked || busy) return
    setBusy(true)
    try { onSession(await api.postVerdict(picked, why.trim())); setThanks(true) }
    catch (e) { note((e as Error).message) }
    finally { setBusy(false) }
  }
  return (
    <section aria-label="Would you actually post this?" className="w-full shrink-0 border-t border-line bg-panel px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="mr-1 text-[14px] font-medium text-zinc-50">Would you actually post this?</span>
        <div role="radiogroup" aria-label="Would you actually post this?" className="flex flex-wrap gap-2">
          {POST_ANSWERS.map((a) => (
            <button key={a.id} type="button" role="radio" aria-checked={picked === a.id} onClick={() => setPicked(a.id)}
                    className={cx('h-8 rounded-full border px-3 text-[13px] transition-colors',
                      picked === a.id ? 'border-accent bg-selected font-medium text-accent' : 'border-line text-zinc-100 hover:border-accent hover:bg-raised')}>
              {a.label}
            </button>
          ))}
        </div>
        <div className="flex-1" />
        <button type="button" className="text-[13px] text-zinc-300 hover:text-zinc-50 hover:underline" onClick={() => setLater(true)}>Not now</button>
      </div>
      {picked && (
        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          <input className={cx(inputCls, 'min-w-[220px] flex-1')} value={why} maxLength={500} autoFocus
                 onChange={(e) => setWhy(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') send() }}
                 aria-label="Why? (optional)" placeholder={picked === 'yes' ? 'What made it work? (optional)' : 'Why? (optional)'} />
          <Button variant="primary" disabled={busy} onClick={send}>{busy ? 'Sending…' : 'Send'}</Button>
        </div>
      )}
    </section>
  )
}
