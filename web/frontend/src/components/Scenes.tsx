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
      <header className="flex shrink-0 items-baseline gap-3 px-4 pb-1 pt-3 text-[12.5px] text-zinc-400">
        <span className="font-medium tabular-nums text-zinc-200">{cards.length} scene{cards.length === 1 ? '' : 's'} · {mmss(total)}</span>
        {locked > 0 && <span className="inline-flex items-center gap-1" title="Make, chat and the sliders leave locked scenes as they are, sound and colour included"><Lock on size={12} />{locked} locked</span>}
        {board.story && <span className="min-w-0 truncate" title={board.story}>You said: “{board.story}”</span>}
        <span className="ml-auto hidden shrink-0 lg:inline">Drag to reorder · lock a scene when it’s right</span>
      </header>
      <div className="flex min-h-0 flex-1 items-start gap-0 overflow-x-auto overflow-y-hidden px-3 pb-3 pt-2"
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
            <div className={cx('w-0.5 shrink-0 self-stretch rounded-full', dropAt === i ? 'bg-accent' : 'bg-transparent')} aria-hidden />
            <Card c={c} n={i + 1} now={now === c.id} naming={naming === c.id}
                  onName={(on) => setNaming(on ? c.id : null)}
                  onSeek={onSeek} onRun={onRun} />
            {i < cards.length - 1 ? (
              <button type="button" title={`Join “${c.title}” and “${cards[i + 1].title}” into one scene`}
                      onClick={() => onRun([{ op: 'merge_beats', beat: c.id }], `You joined “${c.title}” and “${cards[i + 1].title}”`)}
                      className="group/j relative mx-0.5 w-3 shrink-0 self-stretch text-zinc-400 hover:text-accent" aria-label={`Join scene ${i + 1} and ${i + 2}`}>
                <span className="absolute inset-y-4 left-1/2 w-px -translate-x-1/2 bg-transparent group-hover/j:bg-accent" aria-hidden />
                <span className="absolute left-1/2 top-12 -translate-x-1/2 rounded-full bg-panel p-px opacity-0 shadow-sm group-hover/j:opacity-100 group-focus-visible/j:opacity-100" aria-hidden>
                  <svg width="12" height="12" viewBox="0 0 16 16"><path d="M8 4v8M4 8h8" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
                </span>
              </button>
            ) : <div className={cx('ml-1 w-0.5 shrink-0 self-stretch rounded-full', dropAt === cards.length ? 'bg-accent' : 'bg-transparent')} aria-hidden />}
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
  const lead = shots[0] ?? c.shots[0]
  return (
    <article draggable={!naming}
             onDragStart={(e) => { e.dataTransfer.setData(MIME, c.id); e.dataTransfer.effectAllowed = 'move' }}
             onClick={() => onSeek(c.start)}
             aria-current={now ? 'true' : undefined}
             className="group flex w-[208px] shrink-0 cursor-pointer flex-col text-left">
      {/* the scene's picture first: its first shot, large, the way a storyboard reads */}
      <div className={cx('relative aspect-video overflow-hidden rounded-md bg-zinc-800 ring-offset-2 ring-offset-panel transition-shadow',
        now ? 'ring-2 ring-accent' : 'group-hover:ring-2 group-hover:ring-zinc-700')}>
        {lead?.thumb && <img src={lead.thumb} alt="" draggable={false} className="size-full object-cover" />}
        <span className="absolute left-1.5 top-1.5 rounded-[4px] bg-black/60 px-1.5 text-[11.5px] font-medium tabular-nums text-white">{n}</span>
        <span className="absolute bottom-1.5 right-1.5 rounded-[4px] bg-black/60 px-1.5 text-[11.5px] font-medium tabular-nums text-white">{c.seconds < 10 ? c.seconds.toFixed(1) : Math.round(c.seconds)} s</span>
        <button type="button" aria-pressed={c.locked}
                title={c.locked ? (c.holds === 'all' || !c.holds
                  ? 'Locked, all of it: its shots, your voice, its sound, colour, words, graphics and effects stay as they are. Make, chat, Length, Smoother cuts and an effect or colour for every shot leave it alone, and the AI can’t change the look, the caption style or the music while it is locked. Click to unlock.'
                  : 'Locked: only its shots and words. Its colour, effects and sound can still change with the rest of the video. Click to unlock.')
                  : 'Lock this scene: later edits that aren’t your own hand leave it exactly as it is now'}
                aria-label={c.locked ? `Unlock “${c.title}”` : `Lock “${c.title}”`}
                onClick={(e) => { e.stopPropagation(); onRun([{ op: 'lock_scene', beat: c.id, on: !c.locked }], `You ${c.locked ? 'unlocked' : 'locked'} “${c.title}”`) }}
                className={cx('absolute right-1.5 top-1.5 grid size-6 place-items-center rounded-[5px] transition-opacity',
                  c.locked ? 'bg-white text-accent shadow-sm' : 'bg-black/55 text-white opacity-0 hover:bg-black/75 group-hover:opacity-100 focus-visible:opacity-100')}>
          <Lock on={c.locked} size={13} />
        </button>
      </div>

      <div className="mt-2 flex items-baseline gap-1.5">
        {naming ? (
          <input autoFocus defaultValue={c.title} aria-label="Scene name"
                 onClick={(e) => e.stopPropagation()}
                 onBlur={(e) => rename(e.currentTarget.value)}
                 onKeyDown={(e) => { if (e.key === 'Enter') rename(e.currentTarget.value); if (e.key === 'Escape') onName(false); e.stopPropagation() }}
                 className="h-6 min-w-0 flex-1 rounded-[4px] border border-accent bg-panel px-1 text-[13.5px] font-semibold text-zinc-100 outline-none" />
        ) : (
          <h3 className="min-w-0 flex-1 truncate text-[13.5px] font-semibold text-zinc-100" title={`${c.title} (double-click to rename)`}
              onDoubleClick={(e) => { e.stopPropagation(); onName(true) }}>{c.title}</h3>
        )}
        {!naming && (
          <button type="button" aria-label={`Rename “${c.title}”`} title="Rename"
                  onClick={(e) => { e.stopPropagation(); onName(true) }}
                  className="shrink-0 rounded px-1 text-[12px] text-zinc-400 opacity-0 hover:text-zinc-100 group-hover:opacity-100 focus-visible:opacity-100">Rename</button>
        )}
      </div>
      <div className="flex items-center gap-1 whitespace-nowrap text-[12px] tabular-nums text-zinc-400">
        <span title="Where it starts in the video">{mmss(c.start)}</span><span aria-hidden>·</span>
        <span>{shots.length} shot{shots.length === 1 ? '' : 's'}</span>
        {c.time && <><span aria-hidden>·</span><span title="When it was filmed">{c.time}</span></>}
      </div>

      {/* its shots, small; the gap between two starts a new scene there */}
      {c.shots.length > 1 && (
        <div className="mt-1.5 flex items-center">
          {c.shots.slice(0, 7).map((s, i) => (
            <div key={s.key} className="flex items-center">
              {i > 0 && (
                <button type="button" title="Start a new scene from this shot"
                        onClick={(e) => { e.stopPropagation(); onRun([{ op: 'split_beat', shot: s.key }], `You split “${c.title}” in two`) }}
                        className="h-6 w-1 shrink-0 rounded-sm hover:bg-accent" aria-label={`Split the scene before shot ${i + 1}`} />
              )}
              <button type="button" title={`Shot ${i + 1} · ${s.seconds.toFixed(1)} s`}
                      onClick={(e) => { e.stopPropagation(); onSeek(starts[i]) }}
                      className="h-6 w-[22px] shrink-0 overflow-hidden rounded-[3px] bg-zinc-800">
                {s.thumb && !s.gap ? <img src={s.thumb} alt="" draggable={false} className="size-full object-cover" /> : null}
              </button>
            </div>
          ))}
          {c.shots.length > 7 && <span className="pl-1 text-[12px] text-zinc-400">+{c.shots.length - 7}</span>}
        </div>
      )}

      {c.locked && (
        // what the lock holds, said under the scene; one click narrows it or widens it again
        <button type="button" onClick={(e) => {
                  e.stopPropagation()
                  const all = c.holds === 'all' || !c.holds
                  onRun([{ op: 'lock_scene', beat: c.id, on: true, ...(all ? { keep: ['cuts', 'type'] } : {}) }],
                    all ? `“${c.title}” now keeps only its shots and words locked` : `“${c.title}” is locked as a whole again`)
                }}
                title={c.holds === 'all' || !c.holds
                  ? 'Everything in this scene is held. Click to hold only its shots and words, so colour, effects and sound can change with the rest of the video.'
                  : 'Only its shots and words are held. Click to hold everything in it again.'}
                className="mt-1.5 flex items-center gap-1 self-start text-[12px] text-accent hover:underline">
          <Lock on size={11} />{c.holds === 'all' || !c.holds ? 'Locked: all of it' : 'Locked: shots and words'}
        </button>
      )}
      {why && (
        <p className="mt-1.5 line-clamp-2 border-l-2 border-accent/50 pl-2 text-[12.5px] leading-snug text-zinc-200"
           title={why.read === 'rules' && why.tag ? 'Your words from the talk; the tag is how they were read' : 'From the talk about your footage'}>
          {why.tag && <span className="font-medium text-accent">{why.tag}{why.text ? ' · ' : ''}</span>}
          {why.text && <>“{why.text}”</>}
        </p>
      )}
      {(c.lines.length > 0 || c.voice) && (
        <div className="mt-1.5 space-y-0.5 text-[12px] leading-snug text-zinc-400">
          {c.lines.slice(0, now ? c.lines.length : 1).map((l, i) => <p key={i} className="truncate" title={`On screen: ${l}`}>“{l.replace(/\n/g, ' · ')}”</p>)}
          {(now ? c.more_lines : c.more_lines + c.lines.length - 1) > 0 && <p>and {now ? c.more_lines : c.more_lines + c.lines.length - 1} more on screen</p>}
          {c.voice && <p>Your voice plays over this</p>}
        </div>
      )}
      {c.from && !why && <p className="mt-1 text-[12px] text-zinc-400">From {c.from.toLowerCase()}</p>}
      {c.suggest && (
        <button type="button" onClick={(e) => { e.stopPropagation(); onRun([{ op: 'retitle_beat', beat: c.id, title: c.suggest }], `You renamed “${c.title}”`) }}
                className="mt-1 self-start text-[12px] text-accent hover:underline">
          Call it “{c.suggest}”
        </button>
      )}
    </article>
  )
}
