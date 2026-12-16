import { useEffect, useState, type ReactNode } from 'react'
import { api, type NamedStyle, type StylePage, type StyleTrait } from '../api'
import { Button, Confirm, Notice, Wordmark, cx, inputCls } from '../ui'

// Your style (backend dna.py; the brief's "Creative DNA"): everything VibeCut
// knows about how the creator's videos look and sound, one line each, with
// where it came from. What a reel showed once does nothing until they say
// yes; what already acts by itself (a habit, the caption voice) can be
// refused here and stops where it lives. The answers saved under a name are
// a style, picked in the two picks before a video is made.

const STRENGTH: Record<string, string> = { '0.5': 'Less', '1': 'As it is', '1.5': 'More' }
/** the server's group names, in the app's own words */
const NAME: Record<string, string> = { words: 'Captions' }
const EMPTY: Record<string, string> = {
  colour: 'Pick a look, save a video as a recipe, or learn from a reel you love.',
  rhythm: 'Save a video as a recipe, or learn from a reel you love.',
  words: 'Retype a few captions, pick a caption style, or save a recipe.',
  motion: 'Pick a transition or an effect and save the video as a recipe.',
  sound: 'Swap a song for another one, or switch the music off on two videos.',
  story: 'Cut or hold the same kind of shot on two videos, or confirm a rule in the chat.',
}
const STATUS_WHY: Record<string, string> = {
  seen_once: 'One reel showed this. It isn’t used until you say yes.',
  tentative: 'Picked once, or common to a set of reels. Not counted as yours until you say so.',
  yours: 'You saved it, confirmed it, or did it on more than one video.',
}

export function YourStyle({ onClose, embedded }: {
  onClose: () => void
  /** inside the studio (the Style mode): the studio's own bar is above it, so it brings none */
  embedded?: boolean
}) {
  const [page, setPage] = useState<StylePage | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [said, setSaid] = useState('')
  const [name, setName] = useState('')
  const [asking, setAsking] = useState<'reset' | 'forget' | null>(null)

  useEffect(() => { api.style().then(setPage).catch((e) => setError((e as Error).message)) }, [])
  const act = async (key: string, what: () => Promise<StylePage>, done = '') => {
    setBusy(key); setError(null)
    try { setPage(await what()); setSaid(done) } catch (e) { setError((e as Error).message) } finally { setBusy(null) }
  }
  const answer = (t: StyleTrait, verdict: 'approved' | 'rejected' | 'clear', scope: 'always' | 'video' = 'always') =>
    act(t.id, () => api.styleTrait({ id: t.id, verdict, scope }))
  const save = () => act('save', async () => {
    const r = await api.styleSave(name.trim())
    setName('')
    return r
  }, `Saved. Pick “${name.trim()}” under “In your style” when you make a video.`)

  const named = page?.styles.filter((s) => s.kind === 'named') ?? []
  const asks = page ? [page.limits.words === 'none' ? 'no words on screen' : page.limits.words === 'few' ? 'a title and no other words' : '',
    page.limits.plain ? 'plain cuts with nothing added' : ''].filter(Boolean) : []
  const L = page?.learnt

  return (
    <div className="flex h-full flex-col overflow-hidden bg-ink">
      {!embedded && (
        <header className="flex h-12 shrink-0 items-center gap-3 border-b border-line bg-ink px-4">
          <Button variant="ghost" size="sm" onClick={onClose}>← Back</Button>
          <Wordmark />
          <span className="text-[13px] text-zinc-400">/ Your style</span>
          <div className="flex-1" />
          <span className="hidden text-[12px] text-muted sm:inline" aria-live="polite">{said || 'Kept on this computer'}</span>
        </header>
      )}

      <main className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-[860px] space-y-8 px-6 py-8">
          <div>
            <h1 className="font-display text-[44px] font-normal leading-none text-zinc-50">Your <i>style</i></h1>
            <p className="mt-1 max-w-[62ch] text-[13px] leading-relaxed text-zinc-400">
              Everything VibeCut knows about how your videos look and sound, and where each thing came from.
              What a reel showed once is not used until you say yes. Say no to anything and it stops, and isn’t offered again.
            </p>
          </div>
          {embedded && said && <Notice tone="ok">{said}</Notice>}
          {error && <Notice tone="bad">{error}</Notice>}
          {!page && !error && <p className="text-[13px] text-muted">Looking…</p>}

          {page && <>
            <section className="rounded-xl border border-line bg-panel px-4 py-3.5">
              <p className="text-[14px] text-zinc-100">
                {page.in_use ? `${page.in_use} thing${page.in_use === 1 ? ' is' : 's are'} in your style now.` : 'Nothing is in your style yet.'}
                {asks.length > 0 && <span className="text-zinc-300"> It asks for {asks.join(' and ')}, so VibeCut adds none of its own.</span>}
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <input value={name} maxLength={40} placeholder="Everyday vlog" aria-label="A name for this style" disabled={!page.can_save}
                       onChange={(e) => setName(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && name.trim()) save() }}
                       className={cx(inputCls, 'max-w-[15rem] py-1.5 text-[13px]')} />
                <Button variant="primary" onClick={save} disabled={!page.can_save || !name.trim() || busy === 'save'}>Save as a style</Button>
                <span className="text-[12px] text-muted">
                  {page.can_save ? 'Keeps what is yours and in use. You pick it when you make a video.'
                    : 'Say yes to something first, or do the same thing on two videos.'}
                </span>
              </div>
              {named.length > 0 && (
                <ul className="mt-3 space-y-2 border-t border-line pt-3">
                  {named.map((s) => <SavedStyle key={s.id + s.name} style={s} busy={busy === s.id}
                                               onRename={(n) => act(s.id, () => api.styleRename(s.id, n))}
                                               onDelete={() => act(s.id, () => api.styleDelete(s.id), `“${s.name}” deleted.`)} />)}
                </ul>
              )}
            </section>

            {page.groups.filter((g) => g.traits.length).map((g, i) => (
              <section key={g.id} className="border-t border-line pt-6">
                <header className="flex items-baseline gap-3">
                  <span className="text-[13px] tabular-nums text-muted">{String(i + 1).padStart(2, '0')}</span>
                  <h2 className="text-[18px] font-semibold leading-tight text-zinc-100">{NAME[g.id] ?? g.name}</h2>
                </header>
                <div className="mt-3 pl-8">
                  <ul className="divide-y divide-line">
                    {g.traits.map((t) => <Trait key={t.id} t={t} busy={busy === t.id} video={page.video} names={page.status_names}
                                                onAnswer={(v, s) => answer(t, v, s)}
                                                onStrength={(x) => act(t.id, () => api.styleTrait({ id: t.id, strength: x }))} />)}
                  </ul>
                </div>
              </section>
            ))}

            {page.groups.some((g) => !g.traits.length) && (
              // one empty state for everything not learnt yet, instead of a "Nothing yet" per section
              <section className="border-t border-line pt-6">
                <h2 className="text-[18px] font-semibold leading-tight text-zinc-100">Not learnt yet</h2>
                <p className="mt-1 text-[13px] text-zinc-300">VibeCut picks these up from what you do. Nothing here is guessed.</p>
                <dl className="mt-4 grid gap-x-6 gap-y-3 sm:grid-cols-[10rem_1fr]">
                  {page.groups.filter((g) => !g.traits.length).map((g) => (
                    <div key={g.id} className="contents">
                      <dt className="text-[14px] font-medium text-zinc-100">{NAME[g.id] ?? g.name}</dt>
                      <dd className="text-[13px] leading-snug text-zinc-300">{EMPTY[g.id]}</dd>
                    </div>
                  ))}
                </dl>
              </section>
            )}

            {page.refused.length > 0 && (
              <details className="border-t border-line pt-6">
                <summary className="cursor-pointer text-[14px] text-zinc-300">What you said no to ({page.refused.length})</summary>
                <ul className="mt-3 space-y-2 pl-8">
                  {page.refused.map((r) => (
                    <li key={r.id} className="flex items-start gap-3">
                      <div className="min-w-0 flex-1">
                        <p className="text-[13px] text-zinc-400 line-through decoration-zinc-600">{r.text}</p>
                        <p className="text-[12px] text-muted">{r.line}</p>
                      </div>
                      {r.back
                        ? <Button size="sm" variant="ghost" disabled={busy === r.id} onClick={() => act(r.id, () => api.styleTrait({ id: r.id, verdict: 'clear' }))}>Bring back</Button>
                        : <span className="text-[12px] text-muted">Gone for good</span>}
                    </li>
                  ))}
                </ul>
              </details>
            )}

            <section className="border-t border-line pt-6">
              <h2 className="text-[14px] text-zinc-300">Take it back</h2>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <Button onClick={() => setAsking('reset')}>Reset my answers</Button>
                <Button variant="danger" onClick={() => setAsking('forget')}>Delete everything VibeCut has learnt</Button>
              </div>
              <p className="mt-2 max-w-[62ch] text-[12px] text-muted">
                Reset takes back every yes, no and “a little more” on this page; what was learnt stays. Delete removes what was learnt itself.
              </p>
            </section>
          </>}
        </div>
      </main>

      {asking === 'reset' && (
        <Confirm title="Reset your answers?" action="Reset" onNo={() => setAsking(null)}
                 onYes={() => { setAsking(null); act('reset', () => api.styleReset(), 'Your answers are reset.') }}
                 text="Every yes, no and “a little less or more” on this page is taken back, and anything you switched off works again. Nothing VibeCut learnt is deleted, and your saved styles stay." />
      )}
      {asking === 'forget' && L && (
        <Confirm title="Delete everything VibeCut has learnt?" action="Delete it all" danger onNo={() => setAsking(null)}
                 onYes={() => { setAsking(null); act('forget', () => api.styleForget(), 'Everything VibeCut had learnt is deleted.') }}
                 text={<>
                   This deletes {list([count(L.reels, 'reel you learnt from', 'reels you learnt from'), count(L.vibes, 'set of reels', 'sets of reels'),
                     count(L.habits, 'habit'), count(L.captions, 'caption edit'), count(L.lines + L.phrases, 'line of yours', 'lines of yours'),
                     count(L.songs, 'song pick'), count(L.picks, 'pick from last time', 'picks from last time'), count(L.answers, 'answer on this page', 'answers on this page')])}.
                   {' '}It keeps what you saved by hand: {list([count(L.kept.recipes, 'recipe'), count(L.kept.styles, 'saved style'),
                     count(L.kept.rules, 'rule you confirmed', 'rules you confirmed'), 'My resources'])}. It can’t be undone.
                 </>} />
      )}
    </div>
  )
}

const count = (n: number, one: string, many = one + 's') => (n ? `${n} ${n === 1 ? one : many}` : '')
const list = (xs: string[]) => {
  const ys = xs.filter(Boolean)
  return ys.length === 0 ? 'nothing (there is nothing yet)' : ys.length === 1 ? ys[0] : ys.slice(0, -1).join(', ') + ' and ' + ys[ys.length - 1]
}

function Trait({ t, busy, video, names, onAnswer, onStrength }: {
  t: StyleTrait; busy: boolean; video: string | null; names: Record<string, string>
  onAnswer: (verdict: 'approved' | 'rejected' | 'clear', scope?: 'always' | 'video') => void
  onStrength: (x: number) => void
}) {
  const chosen = t.acts === 'chosen'
  const thisVideoNo = t.refused && chosen                    // refused for the open video only (else it would be off the list)
  let state: ReactNode = null
  if (thisVideoNo) state = <>Not for {video ? `“${video}”` : 'this video'}</>
  else if (t.in_use && chosen) state = <><Dot />In your style{t.scope === 'video' ? `, for ${video ? `“${video}”` : 'this video'} only` : ''}</>
  else if (t.in_use) state = <><Dot />At work</>
  else if (t.instead) state = <>{chosen ? 'You said yes, but' : 'When you pick your style,'} “{t.instead}” is used instead</>
  return (
    <li className="flex flex-wrap items-start gap-x-4 gap-y-2 py-3.5">
      <Picture t={t} />
      <div className="min-w-[14rem] flex-1">
        <p className={cx('text-[14px] leading-snug', t.in_use ? 'text-zinc-100' : 'text-zinc-300')}>{t.text}</p>
        <p className="mt-0.5 text-[12px] text-muted">{t.source.line}</p>
        <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px]">
          <span title={STATUS_WHY[t.status]}
                className={cx('rounded-md border px-2 py-0.5', t.status === 'yours' ? 'border-accent/50 text-accent' : 'border-line text-zinc-400')}>
            {names[t.status] ?? t.status}
          </span>
          {state && <span className="flex items-center gap-1.5 text-zinc-300">{state}</span>}
        </p>
        {t.strengths && t.in_use && (
          <div className="mt-2 inline-flex overflow-hidden rounded-lg border border-line" role="radiogroup" aria-label={`How much of “${t.text}”`}>
            {t.strengths.map((x) => (
              <button key={x} type="button" role="radio" aria-checked={(t.strength ?? 1) === x} disabled={busy} onClick={() => onStrength(x)}
                      className={cx('px-2.5 py-1 text-[12px]', (t.strength ?? 1) === x ? 'bg-raised text-zinc-100' : 'text-zinc-400 hover:text-zinc-200')}>
                {STRENGTH[String(x)] ?? `${x}×`}
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="flex shrink-0 flex-wrap items-center justify-end gap-1.5">
        {t.fixed ? <span className="text-[12px] text-muted">Just so you know</span>
          : thisVideoNo ? <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAnswer('clear')}>Change my mind</Button>
          : chosen ? <>
              {!t.approved && <Button size="sm" variant="primary" disabled={busy} onClick={() => onAnswer('approved', 'always')}>Use it</Button>}
              {!t.approved && video && <Button size="sm" disabled={busy} onClick={() => onAnswer('approved', 'video')}>Just this video</Button>}
              {t.approved && !t.in_use && <Button size="sm" variant="primary" disabled={busy} onClick={() => onAnswer('approved', t.scope ?? 'always')}>Use this one</Button>}
              {t.approved && t.in_use && video && (t.scope === 'video'
                ? <Button size="sm" disabled={busy} onClick={() => onAnswer('approved', 'always')}>Every video</Button>
                : <Button size="sm" disabled={busy} onClick={() => onAnswer('approved', 'video')}>Only this video</Button>)}
              {t.approved && <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAnswer('clear')}>Stop using</Button>}
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAnswer('rejected', 'always')}>Not for me</Button>
            </>
          : <>
              {t.status !== 'yours' && <Button size="sm" disabled={busy} onClick={() => onAnswer('approved', 'always')}>Yes, that’s me</Button>}
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAnswer('rejected', 'always')}>Not for me</Button>
            </>}
      </div>
    </li>
  )
}

const Dot = () => <span className="inline-block size-1.5 rounded-full bg-frost" aria-hidden />

/** The evidence you can see: a frame of the video a recipe was saved from, or a swatch of the colours. */
function Picture({ t }: { t: StyleTrait }) {
  const [gone, setGone] = useState(false)
  if (t.swatch?.length) {
    return (
      <span className="mt-1 flex h-10 w-14 shrink-0 overflow-hidden rounded-md border border-line" role="img" aria-label="Its colours">
        {t.swatch.map((c, i) => <span key={i} className="flex-1" style={{ background: c }} />)}
      </span>
    )
  }
  if (t.frame && !gone) {
    return <img src={t.frame} alt="" onError={() => setGone(true)} className="mt-1 h-10 w-14 shrink-0 rounded-md border border-line object-cover" />
  }
  return <span className="mt-1 h-10 w-14 shrink-0" aria-hidden />
}

function SavedStyle({ style, busy, onRename, onDelete }: {
  style: NamedStyle; busy: boolean; onRename: (name: string) => void; onDelete: () => void
}) {
  const [mode, setMode] = useState<'rename' | 'delete' | null>(null)
  const [name, setName] = useState(style.name)     // remounted on rename (its key), so this starts from the new name
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
      {mode === 'rename' ? <>
        <input autoFocus value={name} maxLength={40} aria-label="Style name" onChange={(e) => setName(e.target.value)}
               onKeyDown={(e) => { if (e.key === 'Enter' && name.trim()) onRename(name.trim()); if (e.key === 'Escape') setMode(null) }}
               className={cx(inputCls, 'max-w-[14rem] py-1 text-[13px]')} />
        <Button size="sm" variant="primary" disabled={busy || !name.trim()} onClick={() => onRename(name.trim())}>Rename</Button>
        <Button size="sm" variant="ghost" onClick={() => setMode(null)}>Cancel</Button>
      </> : mode === 'delete' ? <>
        <span className="text-[13px] text-zinc-200">Delete “{style.name}”? It can’t be brought back.</span>
        <Button size="sm" variant="danger" disabled={busy} onClick={onDelete}>Delete</Button>
        <Button size="sm" variant="ghost" onClick={() => setMode(null)}>Keep it</Button>
      </> : <>
        <div className="min-w-0 flex-1">
          <p className="text-[14px] text-zinc-100">{style.name} <span className="text-[12px] text-muted">· {style.traits} thing{style.traits === 1 ? '' : 's'}</span></p>
          <p className="text-[12px] text-muted">{style.line}</p>
        </div>
        <button type="button" className="text-[12px] text-accent hover:underline" onClick={() => setMode('rename')}>Rename</button>
        <button type="button" className="text-[12px] text-rose-300 hover:underline" onClick={() => setMode('delete')}>Delete</button>
      </>}
    </li>
  )
}
