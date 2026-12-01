import { useState } from 'react'
import { api, type MatchPreview } from '../api'
import type { Session } from '../types'
import type { SeqItem } from '../sequence'
import { Button, cx } from '../ui'
import { moodId, toneCss, toneId, tonesOf, type Mood, type Tone } from '../toneView'

// Match my clips (backend match.py): each shot's brightness and colour cast
// brought toward the rest of its own part. Only when asked: the proposal is
// shown shot by shot, before and after, and nothing changes until she says
// so. One step, undone as one.

/** The SVG filters the tones are drawn with: the same numbers the export uses. */
export function ToneDefs({ tones, moods = [] }: { tones: Tone[]; moods?: Mood[] }) {
  if (!tones.length && !moods.length) return null
  return (
    <svg width="0" height="0" aria-hidden className="pointer-events-none absolute">
      {moods.map((m) => (
        // the look leaned (backend moods.py): warmth and light, then contrast, then colour
        <filter key={moodId(m)} id={moodId(m)} x="0" y="0" width="100%" height="100%" colorInterpolationFilters="sRGB">
          <feComponentTransfer>
            <feFuncR type="gamma" amplitude={m.r} exponent={m.p} offset="0" />
            <feFuncG type="gamma" amplitude="1" exponent={m.p} offset="0" />
            <feFuncB type="gamma" amplitude={m.b} exponent={m.p} offset="0" />
          </feComponentTransfer>
          <feComponentTransfer>
            <feFuncR type="linear" slope={m.k} intercept={(1 - m.k) / 2} />
            <feFuncG type="linear" slope={m.k} intercept={(1 - m.k) / 2} />
            <feFuncB type="linear" slope={m.k} intercept={(1 - m.k) / 2} />
          </feComponentTransfer>
          <feColorMatrix type="saturate" values={String(m.s)} />
        </filter>
      ))}
      {tones.map((t) => (
        <filter key={toneId(t)} id={toneId(t)} x="0" y="0" width="100%" height="100%" colorInterpolationFilters="sRGB">
          <feComponentTransfer>
            <feFuncR type="gamma" amplitude={t.r} exponent={t.p} offset="0" />
            <feFuncG type="gamma" amplitude="1" exponent={t.p} offset="0" />
            <feFuncB type="gamma" amplitude={t.b} exponent={t.p} offset="0" />
          </feComponentTransfer>
        </filter>
      ))}
    </svg>
  )
}

const pts = (v: number) => Math.round(v * 100)

export function MatchClips({ items, item, onSession, onOps, onSeek, note }: {
  items: SeqItem[]
  item: SeqItem | null                 // the clicked shot, if any
  onSession: (s: Session) => void      // a change landed: show it, offer Undo
  onOps: (ops: Record<string, unknown>[], label: string) => void
  onSeek: (t: number) => void
  note: (m: string) => void
}) {
  const [p, setP] = useState<MatchPreview | null>(null)
  const [strength, setStrength] = useState(1)
  const [busy, setBusy] = useState(false)
  const matched = items.filter((it) => it.kind === 'shot' && it.tone).length

  const look = async (s = strength) => {
    setBusy(true)
    try { setP(await api.matchPreview(s)) } catch (e) { note((e as Error).message) } finally { setBusy(false) }
  }
  const yes = async () => {
    setBusy(true)
    try { onSession(await api.match(strength)); setP(null) } catch (e) { note((e as Error).message) } finally { setBusy(false) }
  }
  const off = async () => {
    setBusy(true)
    try { onSession(await api.matchClear()); setP(null) } catch (e) { note((e as Error).message) } finally { setBusy(false) }
  }

  if (item?.kind === 'shot' && !p) {
    return item.tone ? (
      <p className="font-serif text-[15px] leading-snug text-zinc-300">
        This shot is matched to the rest of its part ({item.tone.p < 1 ? 'brightened' : item.tone.p > 1 ? 'darkened' : 'colour only'}).{' '}
        <button type="button" className="text-accent hover:underline"
                onClick={() => onOps([{ op: 'set_shot', shot: item.key, tone: null }], 'This shot is back to how it was filmed')}>Take it off this shot</button>
      </p>
    ) : null
  }

  return (
    <div className="space-y-3">
      <p className="font-serif text-[15px] leading-snug text-zinc-300">
        Shots in the same part of the day can come out lighter, darker or a different white from each other. This evens each one toward the rest of its part.
        Between parts nothing changes: a warm room after a cool street is the day.
      </p>
      {!p ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="md" disabled={busy} onClick={() => look()}>{busy ? 'Looking…' : matched ? 'Look again' : 'Show me what it would change'}</Button>
          {matched > 0 && <>
            <span className="text-[12px] text-muted">{matched} shot{matched === 1 ? ' is' : 's are'} matched.</span>
            <button type="button" disabled={busy} className="text-[12px] text-accent hover:underline" onClick={off}>Take it all off</button>
          </>}
        </div>
      ) : (
        <>
          <ToneDefs tones={tonesOf(p.shots)} />
          {p.shots.length === 0 ? (
            <p className="font-serif text-[15px] text-zinc-100">
              {strength === 0 ? 'At zero nothing changes.' : 'Your clips already match inside each part. Nothing to change.'}
            </p>
          ) : (
            <ul className="space-y-2">
              {p.shots.map((r) => (
                <li key={r.key} className="rounded-xl border border-line p-2">
                  <button type="button" onClick={() => onSeek(r.at)} title="Go to this shot" className="flex w-full gap-1.5">
                    <figure className="min-w-0 flex-1">
                      <img src={r.thumb} alt="" className="aspect-video w-full rounded-md bg-black object-cover" />
                      <figcaption className="mt-0.5 text-left text-[10px] text-muted">As filmed · {pts(r.before.m)}</figcaption>
                    </figure>
                    <figure className="min-w-0 flex-1">
                      <img src={r.thumb} alt="" className="aspect-video w-full rounded-md bg-black object-cover" style={{ filter: toneCss(r.tone) }} />
                      <figcaption className="mt-0.5 text-left text-[10px] text-muted">Matched · {pts(r.after.m)}</figcaption>
                    </figure>
                  </button>
                  <p className="mt-1 text-[12px] leading-snug text-zinc-300">
                    <span className="text-zinc-100">Shot {r.n}.</span> {r.why}
                    {!r.cast_read && ' Too little grey in it to read its colour, so only its brightness moves.'}
                  </p>
                </li>
              ))}
            </ul>
          )}
          <p className="text-[11px] leading-snug text-muted">
            {[p.same ? `${p.same} already match` : '', p.alone ? `${p.alone} ${p.alone === 1 ? 'is' : 'are'} alone in ${p.alone === 1 ? 'its' : 'their'} part` : '',
              p.unread ? `${p.unread} couldn’t be read` : ''].filter(Boolean).join(' · ')}
            {(p.same || p.alone || p.unread) ? '. ' : ''}Brightness is on a scale of 0 to 100. These limits are first guesses.
          </p>
          <label className="flex items-center gap-2 text-[12px] text-zinc-300">
            How far
            <input type="range" min={0} max={1} step={0.1} value={strength} disabled={busy}
                   onChange={(e) => setStrength(Number(e.target.value))}
                   onPointerUp={() => look(strength)} onKeyUp={() => look(strength)} className="flex-1" />
            <span className="w-9 text-right tabular-nums">{Math.round(strength * 100)}%</span>
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="primary" size="md" disabled={busy || (!p.shots.length && !matched)} onClick={yes}>
              {p.shots.length ? `Match ${p.shots.length === 1 ? 'this shot' : `these ${p.shots.length} shots`}` : 'Take the match off'}
            </Button>
            <Button variant="ghost" size="md" disabled={busy} onClick={() => setP(null)}>Leave them</Button>
          </div>
          <p className={cx('text-[11px] text-muted')}>Nothing changes until you press. It is one step, and Undo takes it back.</p>
        </>
      )}
    </div>
  )
}
