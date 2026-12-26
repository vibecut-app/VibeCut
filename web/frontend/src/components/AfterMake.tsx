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




// Since 2026-12-26 (sarah: the Watch page "is not a good ui") the quick edits
// are one button in the bar under the video that opens a small sheet above
// it, instead of a row of chips that made the page read like a survey; the
// sheet also holds "Tell me as you watch" (the review pass).
export function QuickEdits({ onSession, onUndo, canAsk, onAsk, note, onTell, told }: {
  onSession: (s: Session, undoable: boolean) => void
  onUndo: (turn: number) => void
  canAsk: boolean                       // someone answers in AI Edit (a key and the switch)
  onAsk: (sentence: string) => void     // put the sentence in the chat box; the creator sends it, seeing its price
  note: (text: string) => void
  onTell: () => void                    // the review pass: say what should change as it plays
  told: number                          // notes already waiting from it
}) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState<QuickAction | null>(null)
  const [said, setSaid] = useState<(QuickSaid & { turn: number | null }) | null>(null)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open && !said) return
    const away = (e: PointerEvent) => { if (box.current && !box.current.contains(e.target as Node)) { setOpen(false); setSaid(null) } }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); setSaid(null) } }
    window.addEventListener('pointerdown', away)
    window.addEventListener('keydown', esc)
    return () => { window.removeEventListener('pointerdown', away); window.removeEventListener('keydown', esc) }
  }, [open, !!said])
  const tap = async (action: QuickAction) => {
    if (busy) return
    setBusy(action); setSaid(null)
    try {
      const r = await api.quick(action)
      const { quick, ...s } = r
      onSession(s as Session, false)
      setSaid({ ...quick, turn: quick.changed ? (s.turns.at(-1)?.id ?? null) : null })
      setOpen(false)
    } catch (e) {
      note((e as Error).message)
      track('action_failed', { what: 'quick_edit', status: (e as { status?: number }).status ?? 0 })
    } finally { setBusy(null) }
  }
  return (
    <div ref={box} className="relative">
      <button type="button" onClick={() => { setOpen((o) => !o); setSaid(null) }} aria-haspopup="menu" aria-expanded={open}
              className={cx('flex h-8 items-center gap-1.5 rounded-md border border-line px-3 text-[13px] text-zinc-100 hover:bg-raised', open && 'bg-raised')}>
        {busy ? <Spinner /> : null}Not quite right?{told ? ` · ${told}` : ''}
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden className={cx('transition-transform', open ? '' : 'rotate-180')}>
          <path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      {open && (
        <div role="menu" aria-label="Quick edits" className="absolute bottom-full right-0 z-40 mb-2 w-72 rounded-lg border border-line bg-panel p-1.5 shadow-2xl shadow-black/40">
          <div className="label px-2.5 pb-1 pt-1.5 text-[12px] text-amber">One tap, one undo</div>
          {QUICK.map((q) => (
            <button key={q.id} type="button" role="menuitem" disabled={!!busy} onClick={() => tap(q.id)}
                    className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-[14px] text-zinc-100 hover:bg-raised disabled:opacity-60">
              {busy === q.id && <Spinner />}{q.label}
            </button>
          ))}
          <div className="my-1 border-t border-line" />
          <button type="button" role="menuitem" onClick={() => { setOpen(false); onTell() }}
                  className="w-full rounded-md px-2.5 py-2 text-left hover:bg-raised">
            <span className="block text-[14px] text-zinc-100">Tell me as you watch{told ? ` · ${told} waiting` : ''}</span>
            <span className="block text-[13px] text-zinc-300">Say or type what should change while it plays</span>
          </button>
        </div>
      )}
      {said && !open && (
        <p role="status" className="absolute bottom-full right-0 z-40 mb-2 w-80 rounded-lg border border-line bg-panel px-3 py-2.5 text-[13px] leading-snug text-zinc-200 shadow-2xl shadow-black/40">
          <span className="font-medium text-zinc-50">{said.label}:</span> {said.turn != null ? said.said.replace(/ Undo puts it back\.$/, '') : said.said}
          {said.turn != null && (
            <> <button type="button" className="font-medium text-accent hover:underline"
                       onClick={() => { onUndo(said.turn!); setSaid(null) }}>Undo</button></>
          )}
          {!said.changed && said.ask && (canAsk
            ? <> <button type="button" className="font-medium text-accent hover:underline" onClick={() => { onAsk(said.ask!); setSaid(null) }}>Ask AI Edit instead</button></>
            : <> AI Edit could try it in words, but AI is off on this copy.</>)}
        </p>
      )}
    </div>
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
