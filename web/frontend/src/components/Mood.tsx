import { useEffect, useState } from 'react'
import type { Board, MoodLevels } from '../types'
import type { SeqItem } from '../sequence'
import { cx } from '../ui'

// A mood per part (backend moods.py): the video keeps its one look, and
// here it is leaned a little for the whole video, one part or one shot,
// along three plain directions. The three add up; a part's own lean
// survives a change to the whole video. Every tap is one undoable step,
// and the player shows it at once (the export draws the same formula).

const AXES: { id: keyof MoodLevels; less: string; more: string }[] = [
  { id: 'warm', less: 'Cooler', more: 'Warmer' },
  { id: 'light', less: 'Darker', more: 'Brighter' },
  { id: 'punch', less: 'Softer', more: 'Punchier' },
]
const MOODS: { id: string; name: string; line: string; levels: MoodLevels }[] = [
  { id: 'soft', name: 'Soft', line: 'a little brighter and gentler', levels: { light: 1, punch: -1 } },
  { id: 'golden', name: 'Golden', line: 'warm, as late light is', levels: { warm: 2 } },
  { id: 'crisp', name: 'Crisp', line: 'cooler, with more bite', levels: { warm: -1, punch: 1 } },
  { id: 'moody', name: 'Moody', line: 'darker, with more bite', levels: { light: -1, punch: 1 } },
]
const STEPS = [-2, -1, 0, 1, 2]

const lv = (m: MoodLevels | null | undefined, a: keyof MoodLevels) => m?.[a] ?? 0
const same = (a: MoodLevels | null | undefined, b: MoodLevels) => AXES.every((x) => lv(a, x.id) === lv(b, x.id))
const any = (m: MoodLevels | null | undefined) => AXES.some((x) => lv(m, x.id) !== 0)

/** "warmer and a little softer": the lean in plain words (the backend's `moods.say`). */
export function sayMood(m: MoodLevels | null | undefined): string {
  const bits = AXES.filter((x) => lv(m, x.id) !== 0).map((x) => {
    const v = lv(m, x.id)
    return (Math.abs(v) === 1 ? 'a little ' : '') + (v > 0 ? x.more : x.less).toLowerCase()
  })
  return bits.length ? bits.join(' and ') : 'as the look has it'
}

type Scope = { kind: 'all' } | { kind: 'beat'; id: string } | { kind: 'shot'; key: string }

export function Mood({ board, item, onOps }: {
  board: Board
  item: SeqItem | null       // the clicked shot, if any
  onOps: (ops: Record<string, unknown>[], label: string) => void
}) {
  const [scope, setScope] = useState<Scope>({ kind: 'all' })
  // clicking a shot points this at its part; "This shot" is one tap from there
  useEffect(() => {
    if (item?.kind === 'shot') setScope({ kind: 'beat', id: item.beat_id })
  }, [item?.key]) // eslint-disable-line react-hooks/exhaustive-deps

  const beat = scope.kind === 'beat' ? board.beats.find((b) => b.id === scope.id) : undefined
  const shot = scope.kind === 'shot' ? board.beats.flatMap((b) => b.shots).find((s) => s.key === scope.key) : undefined
  const gone = (scope.kind === 'beat' && !beat) || (scope.kind === 'shot' && !shot)
  useEffect(() => { if (gone) setScope({ kind: 'all' }) }, [gone])

  const now: MoodLevels = (scope.kind === 'all' ? board.mood : scope.kind === 'beat' ? beat?.mood : shot?.mood) ?? {}
  const name = scope.kind === 'all' ? 'The whole video' : scope.kind === 'beat' ? `“${beat?.title ?? ''}”` : 'This shot'
  const where = scope.kind === 'all' ? { all: true } : scope.kind === 'beat' ? { beat: scope.id } : { shot: (scope as { key: string }).key }
  const set = (next: MoodLevels) => {
    if (same(now, next)) return
    onOps([{ op: 'set_mood', ...where, warm: lv(next, 'warm'), light: lv(next, 'light'), punch: lv(next, 'punch') }],
      any(next) ? `${name} is ${sayMood(next)}` : `${name} is back as the look has it`)
  }
  const pill = (on: boolean) => cx('flex items-center gap-1 rounded-full border px-2.5 py-1 text-[12px]',
    on ? 'border-accent bg-accent/15 text-zinc-100' : 'border-line text-zinc-300 hover:text-zinc-100')
  const dot = <span className="size-1.5 rounded-full bg-accent" aria-label="leaned" />

  return (
    <div className="space-y-3">
      <p className="font-serif text-[15px] leading-snug text-zinc-300">
        Your video keeps its one look. Here you lean it a little, for all of it, for one part of the day, or for one shot. They add up.
      </p>
      <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="What to lean">
        <button type="button" role="radio" aria-checked={scope.kind === 'all'} onClick={() => setScope({ kind: 'all' })} className={pill(scope.kind === 'all')}>
          Whole video{any(board.mood) && dot}
        </button>
        {board.beats.map((b) => (
          <button key={b.id} type="button" role="radio" aria-checked={scope.kind === 'beat' && scope.id === b.id}
                  onClick={() => setScope({ kind: 'beat', id: b.id })} className={pill(scope.kind === 'beat' && scope.id === b.id)} title={b.title}>
            <span className="max-w-[9rem] truncate">{b.title || 'A part'}</span>{any(b.mood) && dot}
          </button>
        ))}
        {item?.kind === 'shot' && (
          <button type="button" role="radio" aria-checked={scope.kind === 'shot'} onClick={() => setScope({ kind: 'shot', key: item.key })} className={pill(scope.kind === 'shot')}>
            This shot{any(board.beats.flatMap((b) => b.shots).find((s) => s.key === item.key)?.mood) && dot}
          </button>
        )}
      </div>

      <div className="flex flex-wrap gap-1.5">
        {MOODS.map((m) => (
          <button key={m.id} type="button" aria-pressed={same(now, m.levels)} title={m.line} onClick={() => set(m.levels)}
                  className={cx('rounded-lg border px-2.5 py-1 font-serif text-[14px]', same(now, m.levels) ? 'border-accent text-accent' : 'border-line text-zinc-200 hover:bg-raised')}>
            {m.name}
          </button>
        ))}
        <button type="button" disabled={!any(now)} onClick={() => set({})}
                className="rounded-lg border border-line px-2.5 py-1 font-serif text-[14px] text-zinc-200 hover:bg-raised disabled:opacity-40">As the look has it</button>
      </div>

      <div className="space-y-2">
        {AXES.map((a) => (
          <div key={a.id} className="grid grid-cols-[4.5rem_1fr_4.5rem] items-center gap-2 text-[12px] text-zinc-400">
            <span className="text-right">{a.less}</span>
            <div className="flex items-center justify-between rounded-full border border-line px-2 py-1" role="radiogroup" aria-label={`${a.less} to ${a.more}`}>
              {STEPS.map((v) => (
                <button key={v} type="button" role="radio" aria-checked={lv(now, a.id) === v}
                        aria-label={v === 0 ? 'As the look has it' : `${Math.abs(v) === 1 ? 'A little' : 'More'} ${(v > 0 ? a.more : a.less).toLowerCase()}`}
                        onClick={() => set({ ...now, [a.id]: v })}
                        className="grid size-5 place-items-center rounded-full hover:bg-raised">
                  <span className={cx('block rounded-full', lv(now, a.id) === v ? 'size-3 bg-accent' : v === 0 ? 'size-2 bg-zinc-500' : 'size-1.5 bg-zinc-600')} />
                </button>
              ))}
            </div>
            <span>{a.more}</span>
          </div>
        ))}
      </div>
      <p className="text-[11px] leading-snug text-muted">
        {name} is {sayMood(now)}. The look’s own colour shows in the exported file; a lean shows here straight away. Each tap is one step, and Undo takes it back.
      </p>
    </div>
  )
}
