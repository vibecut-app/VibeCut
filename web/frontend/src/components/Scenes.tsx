import { useState } from 'react'
import type { SceneCard, Storyboard } from '../types'
import { phStore, useStore } from '../transport'
import { cx } from '../ui'

// The Scenes view: the same edit as the timeline, read as scenes a person
// would name. One card per part of the board (backend scenes.py): its name,
// how long it runs, its shots, the words on screen, whether her voice plays
// over it and what she said it is for. Everything here is an op on the same
// log as the timeline's (lock_scene, move_beat, retitle_beat, split_beat,
// merge_beats), so the two can't disagree and every change undoes.

const MIME = 'application/x-vibecut-scene'
// scenes are read in seconds, not frames: 0:07, 1:32
const mmss = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`

const Lock = ({ on, size = 15 }: { on: boolean; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
    <rect x="5" y="11" width="14" height="9" rx="2" fill={on ? 'currentColor' : 'none'} fillOpacity={on ? 0.18 : 0} />
    <path d={on ? 'M8 11V8a4 4 0 0 1 8 0v3' : 'M8 11V8a4 4 0 0 1 7.5-2'} />
  </svg>
)

export function Scenes({ board, height, onSeek, onRun }: {
  board: Storyboard
  height: number
  onSeek: (t: number) => void
  onRun: (ops: Record<string, unknown>[], label: string) => void
}) {
  const ph = useStore(phStore)
  const [dropAt, setDropAt] = useState<number | null>(null)
  const [naming, setNaming] = useState<string | null>(null)
  const cards = board.cards
  const total = cards.length ? cards[cards.length - 1].end : 0
  const locked = cards.filter((c) => c.locked).length
  const now = cards.find((c) => ph >= c.start - 1e-3 && ph < c.end - 1e-3)?.id ?? null

  const move = (id: string, to: number) => {
    const from = cards.findIndex((c) => c.id === id)
    if (from < 0) return
    const at = to > from ? to - 1 : to          // the index once it has been lifted out
    if (at === from) return
    onRun([{ op: 'move_beat', beat: id, to_index: at }], `You moved “${cards[from].title}”`)
  }

  return (
    <section className="flex min-h-0 shrink-0 flex-col font-sans" style={{ height }} aria-label="Scenes">
      <header className="flex shrink-0 items-baseline gap-3 px-4 pb-1 pt-2.5 text-[12px] text-muted">
        <span className="text-zinc-300">{cards.length} scene{cards.length === 1 ? '' : 's'} · {mmss(total)}</span>
        {locked > 0 && <span className="inline-flex items-center gap-1"><Lock on size={12} />{locked} locked: Make, chat and the sliders leave {locked === 1 ? 'it' : 'them'} as {locked === 1 ? 'it is' : 'they are'}, sound and colour included</span>}
        {board.story && <span className="min-w-0 truncate" title={board.story}>You said: “{board.story}”</span>}
        <span className="ml-auto shrink-0">Click a scene to go there · drag to reorder · lock one when it’s right</span>
      </header>
      <div className="flex min-h-0 flex-1 items-stretch gap-0 overflow-x-auto overflow-y-hidden px-3 pb-3 pt-1"
           onDragOver={(e) => { if (e.dataTransfer.types.includes(MIME)) e.preventDefault() }}
           onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setDropAt(null) }}
           onDrop={(e) => {
             const id = e.dataTransfer.getData(MIME)
             e.preventDefault()
             if (id && dropAt != null) move(id, dropAt)
             setDropAt(null)
           }}>
        {cards.map((c, i) => (
          <div key={c.id} className="flex shrink-0 items-stretch"
               onDragOver={(e) => {
                 if (!e.dataTransfer.types.includes(MIME)) return
                 e.preventDefault()
                 const r = e.currentTarget.getBoundingClientRect()
                 setDropAt(e.clientX < r.left + r.width / 2 ? i : i + 1)
               }}>
            <div className={cx('w-1 shrink-0 rounded-full', dropAt === i ? 'bg-accent' : 'bg-transparent')} aria-hidden />
            <Card c={c} n={i + 1} now={now === c.id} naming={naming === c.id}
                  onName={(on) => setNaming(on ? c.id : null)}
                  onSeek={onSeek} onRun={onRun} />
            {i < cards.length - 1 ? (
              <button type="button" title={`Join “${c.title}” and “${cards[i + 1].title}” into one scene`}
                      onClick={() => onRun([{ op: 'merge_beats', beat: c.id }], `You joined “${c.title}” and “${cards[i + 1].title}”`)}
                      className="group/j relative mx-0.5 w-4 shrink-0 self-stretch text-muted hover:text-accent" aria-label={`Join scene ${i + 1} and ${i + 2}`}>
                <span className="absolute inset-y-6 left-1/2 w-px -translate-x-1/2 bg-line group-hover/j:bg-accent" aria-hidden />
                <span className="absolute left-1/2 top-1/2 hidden -translate-x-1/2 -translate-y-1/2 rounded-md border border-line bg-panel px-1 py-0.5 text-[10px] leading-none group-hover/j:block">join</span>
              </button>
            ) : <div className={cx('ml-1 w-1 shrink-0 rounded-full', dropAt === cards.length ? 'bg-accent' : 'bg-transparent')} aria-hidden />}
          </div>
        ))}
      </div>
    </section>
  )
}

function Card({ c, n, now, naming, onName, onSeek, onRun }: {
  c: SceneCard; n: number; now: boolean; naming: boolean
  onName: (on: boolean) => void
  onSeek: (t: number) => void
  onRun: (ops: Record<string, unknown>[], label: string) => void
}) {
  const shots = c.shots.filter((s) => !s.gap)
  const rename = (title: string) => {
    onName(false)
    const t = title.trim()
    if (t && t !== c.title) onRun([{ op: 'retitle_beat', beat: c.id, title: t }], `You renamed “${c.title}”`)
  }
  // where each shot starts, so a click on its picture goes to that moment
  const starts = c.shots.reduce<number[]>((at, _s, i) => [...at, i ? at[i - 1] + c.shots[i - 1].seconds : c.start], [])
  const why = c.purpose
  return (
    <article draggable={!naming}
             onDragStart={(e) => { e.dataTransfer.setData(MIME, c.id); e.dataTransfer.effectAllowed = 'move' }}
             onClick={() => onSeek(c.start)}
             aria-current={now ? 'true' : undefined}
             className={cx('group flex w-[236px] shrink-0 cursor-pointer flex-col gap-1.5 overflow-hidden rounded-xl border bg-ink/40 p-2.5 text-left',
               now ? 'border-accent/70 ring-1 ring-accent/40' : 'border-line hover:border-zinc-600',
               c.locked && 'bg-raised/60')}>
      <div className="flex items-start gap-1.5">
        <span className="mt-0.5 shrink-0 text-[11px] tabular-nums text-muted">{n}</span>
        {naming ? (
          <input autoFocus defaultValue={c.title} aria-label="Scene name"
                 onClick={(e) => e.stopPropagation()}
                 onBlur={(e) => rename(e.currentTarget.value)}
                 onKeyDown={(e) => { if (e.key === 'Enter') rename(e.currentTarget.value); if (e.key === 'Escape') onName(false); e.stopPropagation() }}
                 className="min-w-0 flex-1 rounded border border-accent/60 bg-ink px-1 font-serif text-[16px] leading-tight text-zinc-100 outline-none" />
        ) : (
          <h3 className="min-w-0 flex-1 truncate font-serif text-[16px] leading-tight text-zinc-100" title={`${c.title} — double-click to rename`}
              onDoubleClick={(e) => { e.stopPropagation(); onName(true) }}>{c.title}</h3>
        )}
        <button type="button" aria-pressed={c.locked}
                title={c.locked ? (c.holds === 'all' || !c.holds
                  ? 'Locked, all of it: its shots, your voice, its sound, colour, words, graphics and effects stay as they are. Make, chat, Length, Smoother cuts and an effect or colour for every shot leave it alone, and the AI can’t change the look, the caption style or the music while it is locked. Click to unlock.'
                  : 'Locked: only its shots and words. Its colour, effects and sound can still change with the rest of the video. Click to unlock.')
                  : 'Lock this scene: later edits that aren’t your own hand leave it exactly as it is now'}
                onClick={(e) => { e.stopPropagation(); onRun([{ op: 'lock_scene', beat: c.id, on: !c.locked }], `You ${c.locked ? 'unlocked' : 'locked'} “${c.title}”`) }}
                className={cx('grid size-6 shrink-0 place-items-center rounded-md', c.locked ? 'bg-accent/15 text-accent' : 'text-muted hover:bg-raised hover:text-zinc-100')}>
          <Lock on={c.locked} />
        </button>
      </div>
      {c.locked && (
        // what the lock holds, said on the card; one click narrows it or widens it again
        <button type="button" onClick={(e) => {
                  e.stopPropagation()
                  const all = c.holds === 'all' || !c.holds
                  onRun([{ op: 'lock_scene', beat: c.id, on: true, ...(all ? { keep: ['cuts', 'type'] } : {}) }],
                    all ? `“${c.title}” now keeps only its shots and words locked` : `“${c.title}” is locked as a whole again`)
                }}
                title={c.holds === 'all' || !c.holds
                  ? 'Everything in this scene is held. Click to hold only its shots and words, so colour, effects and sound can change with the rest of the video.'
                  : 'Only its shots and words are held. Click to hold everything in it again.'}
                className="-mt-0.5 self-start rounded px-1 text-left text-[10.5px] leading-tight text-muted hover:bg-raised hover:text-zinc-100">
          {c.holds === 'all' || !c.holds ? 'Locked: all of it' : 'Locked: shots and words only'}
        </button>
      )}

      <div className="flex items-center gap-1 whitespace-nowrap text-[11px] tabular-nums text-muted">
        <span title="Where it starts in the video">{mmss(c.start)}</span><span aria-hidden>·</span>
        <span>{c.seconds < 10 ? c.seconds.toFixed(1) : Math.round(c.seconds)} s</span><span aria-hidden>·</span>
        <span>{shots.length} shot{shots.length === 1 ? '' : 's'}</span>
        {c.time && <span className="ml-auto" title="When it was filmed">{c.time}</span>}
      </div>

      <div className="flex items-center gap-0.5">
        {c.shots.slice(0, 5).map((s, i) => (
          <div key={s.key} className="flex items-center gap-0.5">
            {i > 0 && (
              <button type="button" title="Start a new scene from this shot"
                      onClick={(e) => { e.stopPropagation(); onRun([{ op: 'split_beat', shot: s.key }], `You split “${c.title}” in two`) }}
                      className="h-9 w-1.5 shrink-0 rounded-sm bg-transparent hover:bg-accent" aria-label={`Split the scene before shot ${i + 1}`} />
            )}
            <button type="button" title={`Shot ${i + 1} · ${s.seconds.toFixed(1)} s`}
                    onClick={(e) => { e.stopPropagation(); onSeek(starts[i]) }}
                    className="h-10 w-9 shrink-0 overflow-hidden rounded-[5px] bg-raised">
              {s.thumb && !s.gap ? <img src={s.thumb} alt="" draggable={false} className="size-full object-cover" /> : null}
            </button>
          </div>
        ))}
        {c.shots.length > 5 && <span className="pl-1 text-[11px] text-muted">+{c.shots.length - 5}</span>}
      </div>

      {(c.lines.length > 0 || c.voice) && (
        <div className="space-y-0.5 text-[12px] leading-snug text-zinc-300">
          {c.lines.map((l, i) => <p key={i} className="truncate" title={`On screen: ${l}`}><span className="text-muted">On screen </span>“{l.replace(/\n/g, ' · ')}”</p>)}
          {c.more_lines > 0 && <p className="text-[11px] text-muted">and {c.more_lines} more</p>}
          {c.voice && <p className="text-[11px] text-muted">Your voice plays over this</p>}
        </div>
      )}

      {why && (
        <p className="mt-auto line-clamp-2 rounded-md bg-accent/10 px-1.5 py-1 text-[12px] leading-snug text-zinc-200"
           title={why.read === 'rules' && why.tag ? 'Your words from the talk; the tag is how they were read' : 'From the talk about your footage'}>
          {why.tag && <span className="text-accent">{why.tag}{why.text ? ' · ' : ''}</span>}
          {why.text && <>“{why.text}”</>}
        </p>
      )}
      {c.from && !why && <p className="mt-auto text-[11px] text-muted">From {c.from.toLowerCase()}</p>}
      {c.suggest && (
        <button type="button" onClick={(e) => { e.stopPropagation(); onRun([{ op: 'retitle_beat', beat: c.id, title: c.suggest }], `You renamed “${c.title}”`) }}
                className={cx('self-start rounded-full border border-line px-2 py-0.5 text-[11px] text-zinc-300 hover:border-accent/60 hover:text-accent', !why && !c.from && 'mt-auto')}>
          Call it “{c.suggest}”
        </button>
      )}
    </article>
  )
}
