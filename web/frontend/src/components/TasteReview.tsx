import { useEffect, useState } from 'react'
import { api, type TasteReviewItem, type TasteReviewPage } from '../api'
import { Button, Notice, Wordmark, cx } from '../ui'

// Teach the taste model (backend taste/review.py, sarah 2026-12-03: "once in
// a while it asks me which videos they scored as high to be actually good").
// After each training round the network's highest rated vlogs, and the two it
// is least sure about, wait here. Her Good / Not good counts three times as
// much as anything else it learns from; Can't tell is never learnt from. The
// picture is the platform's own thumbnail, loaded from YouTube by this
// browser; VibeCut keeps nothing of the video.

const GROUP: Record<string, string> = { long: 'long vlogs', short: 'shorts' }
const where = (url: string) => /tiktok\.com/.test(url) ? 'TikTok' : /instagram\.com/.test(url) ? 'Instagram' : 'YouTube'

export function TasteReview({ onClose }: { onClose: () => void }) {
  const [page, setPage] = useState<TasteReviewPage | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [said, setSaid] = useState('')

  useEffect(() => { api.tasteReview().then(setPage).catch((e) => setError((e as Error).message)) }, [])
  const act = async (key: string, what: () => Promise<TasteReviewPage>, done = '') => {
    setBusy(key); setError(null)
    try { setPage(await what()); setSaid(done) } catch (e) { setError((e as Error).message) } finally { setBusy(null) }
  }
  const answer = (x: TasteReviewItem, mark: 'good' | 'not' | 'skip') =>
    act(x.id, () => api.tasteMark(x.id, mark), mark === 'skip' ? 'Skipped. It won’t be shown again.' : 'Kept. The next round learns from it.')

  const agree = page ? Object.entries(page.agreement).filter(([, a]) => a && a.pairs) : []

  return (
    <div className="flex h-full flex-col overflow-hidden bg-ink">
      <header className="flex h-12 shrink-0 items-center gap-3 border-b border-line bg-ink px-4">
        <Button variant="ghost" size="sm" onClick={onClose}>← Back</Button>
        <Wordmark />
        <span className="text-[13px] text-zinc-400">/ Teach the taste model</span>
        <div className="flex-1" />
        <span className="hidden text-[11px] text-muted sm:inline" aria-live="polite">{said || 'Free · nothing of the videos is kept'}</span>
      </header>

      <main className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-[960px] space-y-6 px-4 py-8 sm:px-6">
          <div>
            <h1 className="font-serif text-[30px] leading-tight text-zinc-100">Is it actually good?</h1>
            <p className="mt-1 max-w-[64ch] text-[13px] leading-relaxed text-zinc-400">
              These are the vlogs the taste model rates highest, plus the ones it can’t make up its mind about.
              Watch a little of each and say whether it’s really well made. Your answer counts three times as much
              as anything else it learns from.
            </p>
          </div>
          {error && <Notice tone="bad">{error}</Notice>}
          {!page && !error && <p className="text-[13px] text-muted">Looking…</p>}

          {page && <>
            <section className="rounded-xl border border-line bg-panel px-4 py-3.5">
              <p className="font-serif text-[17px] text-zinc-100">
                {page.marked ? `You’ve marked ${page.marked} so far.` : 'You haven’t marked any yet.'}
                {' '}
                <span className="text-zinc-300">
                  {agree.length
                    ? agree.map(([g, a]) => `On ${GROUP[g] ?? g} by creators it never saw, it agrees with you ${Math.round((a!.net ?? 0) * 100)}% of the time.`).join(' ')
                    : 'Once you’ve marked a few, each round says how often it agrees with you.'}
                </span>
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <Button size="sm" disabled={busy === 'build'} onClick={() => act('build', () => api.tasteReviewBuild(), 'Scored again with the latest round.')}>
                  {busy === 'build' ? 'Scoring…' : 'Score them again'}
                </Button>
                <span className="text-[12px] text-muted">
                  {page.built ? `Listed ${page.built}. The nightly run lists new ones after each round.` : 'The nightly run lists new ones after each round.'}
                </span>
              </div>
            </section>

            {page.items.length === 0
              ? <p className="text-[13px] text-muted">Nothing to look at right now. Press “Score them again”, or come back after tonight’s run.</p>
              : <ul className="grid gap-4 sm:grid-cols-2">
                  {page.items.map((x) => <Card key={x.id} x={x} busy={busy === x.id} onAnswer={(m) => answer(x, m)} />)}
                </ul>}
          </>}
        </div>
      </main>
    </div>
  )
}

function Card({ x, busy, onAnswer }: { x: TasteReviewItem; busy: boolean; onAnswer: (m: 'good' | 'not' | 'skip') => void }) {
  const [broken, setBroken] = useState(false)
  const why = x.why === 'unsure'
    ? `On the fence: #${x.rank} of ${x.of} ${GROUP[x.group] ?? x.group}`
    : `Rated #${x.rank} of ${x.of} ${GROUP[x.group] ?? x.group}`
  return (
    <li className={cx('overflow-hidden rounded-xl border border-line bg-panel', busy && 'opacity-60')}>
      <a href={x.url ?? undefined} target="_blank" rel="noreferrer" className="relative block aspect-video bg-black">
        {x.thumb && !broken
          ? <img src={x.thumb} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setBroken(true)}
                 className="h-full w-full object-cover" />
          : <span className="flex h-full items-center justify-center text-[12px] text-muted">No picture</span>}
        {x.url && <span className="absolute bottom-2 right-2 rounded bg-black/70 px-2 py-0.5 text-[11px] text-zinc-100">Watch on {where(x.url)} ↗</span>}
      </a>
      <div className="space-y-2 px-3.5 py-3">
        <p className={cx('text-[11px]', x.why === 'unsure' ? 'text-amber-300' : 'text-muted')}>{why}</p>
        <p className="line-clamp-2 font-serif text-[16px] leading-snug text-zinc-100">{x.title}</p>
        {x.creator && <p className="truncate text-[12px] text-zinc-400">{x.creator}</p>}
        <div className="flex flex-wrap gap-2 pt-1">
          <Button size="sm" variant="primary" disabled={busy} onClick={() => onAnswer('good')}>Good</Button>
          <Button size="sm" disabled={busy} onClick={() => onAnswer('not')}>Not good</Button>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAnswer('skip')}>Can’t tell</Button>
        </div>
      </div>
    </li>
  )
}
