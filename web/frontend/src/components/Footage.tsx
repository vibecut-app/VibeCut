import { ACCEPT } from '../drop'
import { useEffect, useRef, useState } from 'react'
import type { Clip, ImportError } from '../types'
import { dur, when } from '../format'
import { Button, Notice, Progress, cx } from '../ui'

// The footage stage: what's in the project, how the reading is going, what
// couldn't be read (with a retry), and the one way forward. Every clip is
// only read; nothing is copied, moved or changed.
//
// What she needs from this page is the rough cut's first call -- which clips
// it keeps, which it leaves out -- and a way to overrule it (sarah,
// 2026-10-06). Since the redesign of 2026-12-09 that is a contact sheet, not
// two stacks: the footage itself fills the page.

export type Importing = { text: string; frac: number | null } | null

export type Side = 'kept' | 'out'
type Decide = 'keep' | 'reject' | 'auto'

const side = (c: Clip): Side => (c.cut?.rejected ? 'out' : 'kept')

/** The decision that moves a clip to the other stack. Going back to the rough
 *  cut's own call is 'auto', so overruling twice leaves no override behind. */
function flipAction(c: Clip): Decide {
  const auto = !!c.cut?.auto_rejected
  if (side(c) === 'kept') return auto ? 'auto' : 'reject'
  return auto ? 'keep' : 'auto'
}

type View = 'all' | Side

export function Footage({ clips, importing, errors, vision, onPick, onRetry, onDecide, onNext, onByHand, canContinue, briefDone }: {
  clips: Clip[]
  importing: Importing
  errors: ImportError[]
  vision: string
  onPick: (files: FileList) => void
  onRetry: (paths: string[]) => void
  /** keep / reject a clip the rough cut left out, or 'auto' to give the call back */
  onDecide: (clip: Clip, action: Decide) => void | Promise<unknown>
  onNext: () => void
  /** skip the story: an empty timeline to put the clips in by hand (only before there is a cut) */
  onByHand?: () => void
  canContinue: boolean
  briefDone: boolean
}) {
  // A contact sheet (sarah's redesign brief, 2026-12-09: "media-first ...
  // inspired by Apple Photos, while preserving the underlying selection
  // logic"). Every clip shows as soon as it's read; the rough cut's call is
  // on each picture (Left out is said in words, not only in colour) and is
  // overruled one clip at a time from its quick look, or many at once by
  // ticking them. The call itself is the same override as before (cut.py).
  const folder = useRef<HTMLInputElement>(null)
  const files = useRef<HTMLInputElement>(null)
  const retryable = errors.map((e) => e.path).filter((p): p is string => !!p)
  const [view, setView] = useState<View>('all')
  const [picked, setPicked] = useState<Set<string>>(new Set())
  const [look, setLook] = useState<string | null>(null)
  const [moved, setMoved] = useState<{ n: number; to: Side; undo: { clip: Clip; action: Decide }[] } | null>(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (!moved) return; const t = setTimeout(() => setMoved(null), 8000); return () => clearTimeout(t) }, [moved])

  // Move clips to a side, one decision each, in order (each one saves).
  const move = async (cs: Clip[], to: Side) => {
    const todo = cs.filter((c) => side(c) !== to)
    if (!todo.length) return
    setBusy(true)
    try {
      for (const c of todo) await onDecide(c, flipAction(c))
      setMoved({ n: todo.length, to, undo: todo.map((c) => ({ clip: c, action: flipAction({ ...c, cut: c.cut ? { ...c.cut, rejected: to === 'out' } : c.cut } as Clip) })) })
    } finally { setBusy(false); setPicked(new Set()) }
  }

  const inputs = (
    <>
      {/* @ts-expect-error -- non-standard but supported everywhere that matters */}
      <input ref={folder} type="file" className="hidden" webkitdirectory="" multiple
             onChange={(e) => { if (e.target.files) onPick(e.target.files); e.target.value = '' }} />
      <input ref={files} type="file" className="hidden" multiple accept={ACCEPT}
             onChange={(e) => { if (e.target.files) onPick(e.target.files); e.target.value = '' }} />
    </>
  )

  if (!clips.length && !importing && !errors.length) {
    return (
      <div className="flex min-h-0 flex-1 flex-col p-8">
        {inputs}
        <h2 className="text-[24px] font-semibold tracking-[-0.01em] text-zinc-100">Add your clips</h2>
        <p className="mt-1 text-[14px] text-zinc-400">Drag a folder of videos onto this window, or choose one. Every clip is read once, on this computer.</p>
        <div className="mt-5 flex gap-2">
          <Button variant="primary" size="lg" onClick={() => files.current?.click()}>Add clips</Button>
          <Button size="lg" onClick={() => folder.current?.click()}>Add a folder</Button>
        </div>
      </div>
    )
  }

  const kept = clips.filter((c) => side(c) === 'kept')
  const out = clips.filter((c) => side(c) === 'out')
  const shown = view === 'all' ? clips : view === 'kept' ? kept : out
  const sel = clips.filter((c) => picked.has(c.id))
  const toggle = (id: string) => setPicked((p) => { const n = new Set(p); if (n.has(id)) n.delete(id); else n.add(id); return n })
  const lookAt = look ? shown.find((c) => c.id === look) ?? clips.find((c) => c.id === look) ?? null : null
  const total = clips.reduce((n, c) => n + c.duration, 0)

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-ink">
      {inputs}
      <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-panel px-5 py-2.5">
        <div className="flex items-baseline gap-2">
          <h2 className="text-[15px] font-semibold text-zinc-100">Clips</h2>
          <span className="text-[13px] tabular-nums text-zinc-400">{clips.length} · {dur(total)}</span>
        </div>
        <div role="tablist" aria-label="Show" className="flex rounded-md bg-raised p-0.5">
          {([['all', 'All', clips.length], ['kept', 'Kept', kept.length], ['out', 'Left out', out.length]] as const).map(([id, label, n]) => (
            <button key={id} type="button" role="tab" aria-selected={view === id} onClick={() => setView(id)}
                    className={cx('flex h-7 items-center gap-1.5 rounded-[5px] px-3 text-[13px] transition-colors',
                      view === id ? 'bg-panel font-medium text-zinc-100 shadow-sm shadow-black/10' : 'text-zinc-400 hover:text-zinc-100')}>
              {label}<span className="tabular-nums text-zinc-400">{n}</span>
            </button>
          ))}
        </div>
        <div className="flex-1" />
        {sel.length > 0 ? (
          <div className="flex items-center gap-2" aria-live="polite">
            <span className="text-[13px] tabular-nums text-zinc-200">{sel.length} selected</span>
            <Button size="sm" disabled={busy} onClick={() => move(sel, 'kept')}>Keep</Button>
            <Button size="sm" disabled={busy} onClick={() => move(sel, 'out')}>Leave out</Button>
            <Button size="sm" variant="ghost" onClick={() => setPicked(new Set())}>Clear</Button>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <Button size="sm" disabled={!!importing} onClick={() => files.current?.click()}>Add clips</Button>
            <Button size="sm" variant="ghost" disabled={!!importing} onClick={() => folder.current?.click()}>Add a folder</Button>
          </div>
        )}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
        {errors.length > 0 && (
          <Notice tone="bad" className="mb-4">
            <div className="flex items-start gap-3">
              <div className="min-w-0 flex-1">
                <div className="font-medium">{errors.length} file{errors.length === 1 ? '' : 's'} couldn’t be read</div>
                <ul className="mt-1 space-y-0.5 text-[12.5px]">
                  {errors.map((e, i) => <li key={i} className="truncate" title={e.path ?? ''}>{e.path ? e.path.split('/').pop() : 'The import'}: {e.error}</li>)}
                </ul>
              </div>
              {retryable.length > 0 && <Button size="sm" disabled={!!importing} onClick={() => onRetry(retryable)}>Try again</Button>}
            </div>
          </Notice>
        )}
        {vision !== 'ready' && clips.length > 0 && (
          <p className="mb-4 text-[13px] text-zinc-400">
            {vision === 'building' ? 'Getting the on-device helper ready that names what’s in each shot…'
              : 'Naming what’s in each shot needs macOS, so similar clips are grouped by colour here.'}
          </p>
        )}
        {!shown.length ? (
          <p className="text-[14px] text-zinc-400">{view === 'out' ? 'Nothing is left out. Every clip goes into the video.' : 'No clips here yet.'}</p>
        ) : (
          <div className="grid grid-cols-[repeat(auto-fill,minmax(168px,1fr))] gap-x-3 gap-y-4">
            {shown.map((c) => <Tile key={c.id} c={c} picked={picked.has(c.id)} anyPicked={picked.size > 0}
                                    onPick={() => toggle(c.id)} onLook={() => setLook(c.id)} />)}
          </div>
        )}
      </div>

      {/* In the page's flow, not floating over it */}
      <div className="flex shrink-0 items-center gap-4 border-t border-line bg-panel px-5 py-3" aria-live="polite">
        {importing ? (
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <Progress className="w-48 shrink-0" frac={importing.frac ?? 0.05} />
            <span className="truncate text-[13px] text-zinc-300">{importing.text}</span>
          </div>
        ) : (
          <div className="min-w-0 flex-1 text-[13px] text-zinc-300">
            {moved
              ? <>Moved {moved.n} clip{moved.n === 1 ? '' : 's'} to {moved.to === 'kept' ? 'Kept' : 'Left out'}. <button type="button" className="text-accent hover:underline"
                  onClick={async () => { const u = moved.undo; setMoved(null); for (const x of u) { const c = clips.find((y) => y.id === x.clip.id); if (c) await onDecide(c, flipAction(c)) } }}>Undo</button></>
              : !clips.length ? 'Add some clips to begin.' : `${kept.length} kept, ${out.length} left out by the rough cut. Click a clip to look at it.`}
          </div>
        )}
        {onByHand && (
          <Button variant="ghost" size="lg" disabled={!canContinue} onClick={onByHand}
                  title="Open an empty timeline and put your clips in yourself. Nothing is made for you.">
            Edit it myself
          </Button>
        )}
        <Button variant="primary" size="lg" disabled={!canContinue} onClick={onNext}
                title={briefDone ? 'On to the story' : 'One optional question, then your video is made'}>
          {briefDone ? 'Continue to Story' : 'Make my video'}
        </Button>
      </div>

      {lookAt && <QuickLook c={lookAt} list={shown} onGo={setLook} onClose={() => setLook(null)}
                            onMove={(to) => move([lookAt], to)} busy={busy} />}
    </div>
  )
}

// One clip on the sheet: its picture filling the tile, its length, a tick to
// select it, and "Left out" with the reason when the rough cut left it out.
// Hovering plays it, muted.
function Tile({ c, picked, anyPicked, onPick, onLook }: { c: Clip; picked: boolean; anyPicked: boolean; onPick: () => void; onLook: () => void }) {
  const [hover, setHover] = useState(false)
  const first = c.shots[0]
  const out = side(c) === 'out'
  const mine = c.cut?.override
  return (
    <div className="group min-w-0" onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)}>
      <div className={cx('relative aspect-[4/5] overflow-hidden rounded-md bg-zinc-800 transition-shadow',
        picked ? 'ring-2 ring-accent ring-offset-2 ring-offset-ink' : 'hover:shadow-md hover:shadow-black/15')}>
        <button type="button" onClick={onLook} aria-label={`Look at ${c.name}`} className="absolute inset-0 block">
          {hover
            ? <video src={`/api/video/${c.id}`} autoPlay muted playsInline loop className="size-full object-cover" />
            : first && <img src={first.thumb} alt="" loading="lazy" draggable={false} className={cx('size-full object-cover transition-opacity', out && 'opacity-60 grayscale-[.3]')} />}
          {out && !hover && <span aria-hidden className="pointer-events-none absolute inset-0 bg-[#5a1420]/35" />}
        </button>
        <button type="button" role="checkbox" aria-checked={picked} aria-label={`Select ${c.name}`} onClick={onPick}
                className={cx('absolute left-2 top-2 grid size-5 place-items-center rounded-full border-[1.5px] transition-opacity',
                  picked ? 'border-accent bg-accent text-white' : 'border-white bg-black/25 text-transparent',
                  picked || anyPicked ? 'opacity-100' : 'opacity-0 group-hover:opacity-100 focus-visible:opacity-100')}>
          <svg width="10" height="10" viewBox="0 0 16 16" aria-hidden><path d="M3.5 8.5l3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </button>
        <span className="pointer-events-none absolute bottom-1.5 right-1.5 rounded-[4px] bg-black/60 px-1.5 py-px text-[11.5px] font-medium tabular-nums text-white">{dur(c.duration)}</span>
        {out && (
          <span className="pointer-events-none absolute bottom-1.5 left-1.5 flex items-center gap-1 rounded-[4px] bg-[#7a1f2b] px-1.5 py-px text-[12px] font-medium text-white">
            <svg width="10" height="10" viewBox="0 0 16 16" aria-hidden><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>Left out
          </span>
        )}
      </div>
      <div className="mt-1.5 flex items-baseline gap-2 px-0.5">
        <span className="min-w-0 flex-1 truncate text-[12.5px] text-zinc-200" title={c.name}>{c.name}</span>
        <span className="shrink-0 text-[12px] tabular-nums text-zinc-400">{when(c.capture_time)}</span>
      </div>
      {out && <p className="mt-0.5 truncate px-0.5 text-[12px] text-zinc-400" title={c.cut?.en}>{mine === 'reject' ? 'You left it out' : c.cut?.en}</p>}
      {!out && mine === 'keep' && c.cut?.auto_rejected && <p className="mt-0.5 truncate px-0.5 text-[12px] text-zinc-400" title={c.cut.en}>You kept it</p>}
    </div>
  )
}

// A clip, large, with its sound: why the rough cut made its call, and the
// one button that overrules it. Arrows step through the sheet.
function QuickLook({ c, list, onGo, onClose, onMove, busy }: {
  c: Clip; list: Clip[]; onGo: (id: string) => void; onClose: () => void; onMove: (to: Side) => void; busy: boolean
}) {
  const i = list.findIndex((x) => x.id === c.id)
  const out = side(c) === 'out'
  const mine = c.cut?.override
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
      if (e.key === 'ArrowRight' && i >= 0 && i < list.length - 1) onGo(list[i + 1].id)
      if (e.key === 'ArrowLeft' && i > 0) onGo(list[i - 1].id)
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [i, list, onClose, onGo])
  const nav = 'grid size-9 place-items-center rounded-md text-white/80 hover:bg-white/10 disabled:opacity-25'
  return (
    <div className="fixed inset-0 z-50 flex flex-col bg-black/60" onPointerDown={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <div className="m-auto flex h-[min(86vh,820px)] w-[min(92vw,1100px)] overflow-hidden rounded-xl bg-panel shadow-xl shadow-black/30">
        <div className="on-video relative flex min-w-0 flex-1 items-center justify-center bg-canvas">
          <video key={c.id} src={`/api/video/${c.id}`} autoPlay controls playsInline className="max-h-full max-w-full" />
          <button type="button" aria-label="Previous clip" disabled={i <= 0} onClick={() => onGo(list[i - 1].id)} className={cx(nav, 'absolute left-3 top-1/2 -translate-y-1/2')}>
            <svg width="18" height="18" viewBox="0 0 16 16" aria-hidden><path d="M10 3.5L5.5 8l4.5 4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg></button>
          <button type="button" aria-label="Next clip" disabled={i < 0 || i >= list.length - 1} onClick={() => onGo(list[i + 1].id)} className={cx(nav, 'absolute right-3 top-1/2 -translate-y-1/2')}>
            <svg width="18" height="18" viewBox="0 0 16 16" aria-hidden><path d="M6 3.5L10.5 8 6 12.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg></button>
        </div>
        <aside className="flex w-[280px] shrink-0 flex-col gap-4 border-l border-line p-5">
          <div className="flex items-start gap-2">
            <div className="min-w-0 flex-1">
              <h3 className="truncate text-[15px] font-semibold text-zinc-100" title={c.name}>{c.name}</h3>
              <p className="mt-0.5 text-[13px] tabular-nums text-zinc-400">{when(c.capture_time) || 'No date'} · {dur(c.duration)}{c.shots.length > 1 ? ` · ${c.shots.length} shots` : ''}</p>
            </div>
            <button type="button" aria-label="Close" onClick={onClose} className="grid size-7 shrink-0 place-items-center rounded-md text-zinc-400 hover:bg-raised hover:text-zinc-100">
              <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg></button>
          </div>
          <div className="border-t border-line pt-4 text-[13px] leading-snug text-zinc-200">
            {out
              ? (mine === 'reject' ? 'You left this clip out.' : <>The rough cut left this out: {c.cut?.en}</>)
              : mine === 'keep' && c.cut?.auto_rejected ? <>You kept this. The rough cut would have left it out: {c.cut.en}</>
                : 'This clip goes into the video.'}
          </div>
          <div className="mt-auto flex flex-col gap-2">
            <Button variant="primary" size="lg" disabled={busy} onClick={() => onMove(out ? 'kept' : 'out')}>{out ? 'Keep this clip' : 'Leave this clip out'}</Button>
            <p className="text-center text-[12px] tabular-nums text-zinc-400">{i + 1} of {list.length} · ← → to step through</p>
          </div>
        </aside>
      </div>
    </div>
  )
}
