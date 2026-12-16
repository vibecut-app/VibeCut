import { ACCEPT } from '../drop'
import { useRef, useState } from 'react'
import type { Clip } from '../types'
import { dur } from '../format'
import { Button, cx } from '../ui'

export const SHOT_MIME = 'application/x-vibecut-shot'

type Tab = 'all' | 'kept' | 'out'

// Media on the edit screen: every clip as a grid, with All / Kept / Left out
// tabs (sarah, 2026-10-16: the layout of her reference picture; before that
// two piles, 2026-10-13). Kept means in the video and wears a tick; Left out
// is the dark red of Footage. Clicking a clip plays it and offers the move
// (no note on why it is out; sarah, 2026-10-20). A move changes the video as
// one undoable turn. A clip can also be dragged onto the timeline.
export function Shelf({ clips, inEdit, onPreview, onMove, onAdd, onPick, busy, byHand = false }: {
  clips: Clip[]
  /** ids of the clips the edit uses */
  inEdit: Set<string>
  onPreview: (clip: Clip) => void
  /** in or out of the video by the rough cut's window (needs a cut); none = no cut yet */
  onMove?: (clip: Clip, into: boolean) => Promise<void>
  /** put the clip on the timeline by hand, after the shot under the playhead */
  onAdd?: (clip: Clip) => void
  /** a cut put together by hand: a clip not in it was never left out by anyone, it just isn't in yet */
  byHand?: boolean
  onPick: (files: FileList) => void
  busy: boolean
}) {
  const folderInput = useRef<HTMLInputElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const [tab, setTab] = useState<Tab>('all')
  const [chosen, setChosen] = useState<string | null>(null)
  const [moving, setMoving] = useState(false)
  const [menu, setMenu] = useState(false)
  const kept = clips.filter((c) => inEdit.has(c.id))
  const out = clips.filter((c) => !inEdit.has(c.id))
  const shown = tab === 'kept' ? kept : tab === 'out' ? out : clips
  const pick = clips.find((c) => c.id === chosen) ?? null

  const tabs: [Tab, string, number | null][] = [['all', 'All', null], ['kept', 'Kept', kept.length], ['out', byHand ? 'Not in yet' : 'Left out', out.length]]

  return (
    <section className="flex min-h-0 min-w-0 flex-1 flex-col">
      <header className="flex h-11 shrink-0 items-center gap-2 border-b border-line px-3">
        <span className="text-[13px] font-semibold text-zinc-100">Media</span>
        <span className="text-[12.5px] tabular-nums text-zinc-400">{clips.length}</span>
        <div className="flex-1" />
        <Button size="sm" disabled={busy} onClick={() => fileInput.current?.click()}>Add clips</Button>
        <div className="relative">
          <Button size="sm" variant="ghost" className="w-7 px-0" aria-label="More ways to add" aria-expanded={menu} onClick={() => setMenu((m) => !m)}>···</Button>
          {menu && (
            <div className="absolute right-0 top-9 z-30 w-48 rounded-lg border border-line bg-panel py-1 shadow-lg shadow-black/15">
              <button type="button" disabled={busy} onClick={() => { setMenu(false); folderInput.current?.click() }}
                      className="flex h-8 w-full items-center px-3 text-left text-[13px] text-zinc-100 hover:bg-raised">Add a folder…</button>
            </div>
          )}
        </div>
        <input ref={fileInput} type="file" className="hidden" multiple accept={ACCEPT}
               onChange={(e) => { if (e.target.files) onPick(e.target.files); e.target.value = '' }} />
        {/* @ts-expect-error -- non-standard but supported everywhere that matters */}
        <input ref={folderInput} type="file" className="hidden" webkitdirectory="" multiple
               onChange={(e) => { if (e.target.files) onPick(e.target.files); e.target.value = '' }} />
      </header>

      {clips.length === 0 ? (
        <button type="button" onClick={() => folderInput.current?.click()}
                className="m-4 grid flex-1 place-items-center rounded-xl border border-dashed border-zinc-700 text-center hover:border-zinc-500">
          <div>
            <div className="text-[15px] text-zinc-200">Drop a folder or clips here</div>
            <div className="mt-1 text-[14px] text-zinc-300">Videos and photos · they stay on this Mac, nothing is uploaded</div>
          </div>
        </button>
      ) : <>
        <div role="tablist" className="mx-3 mt-3 flex shrink-0 rounded-md bg-raised p-0.5">
          {tabs.map(([id, name, n]) => (
            <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
                    className={cx('flex h-7 flex-1 items-center justify-center gap-1.5 rounded-[5px] text-[12.5px]',
                      tab === id ? 'bg-panel text-accent shadow-sm' : id === 'out' && !byHand ? 'text-rose-200 hover:bg-panel/60' : 'text-zinc-300 hover:bg-panel/60')}>
              {name}
              {n != null && <span className="text-[12px] tabular-nums text-zinc-400">{n}</span>}
            </button>
          ))}
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto p-3">
          {!shown.length
            ? <p className="mt-10 text-center text-[14px] text-zinc-200">{tab === 'out' ? 'Every clip is in the video.' : 'Nothing in the video yet.'}</p>
            : (
              <div className="grid auto-rows-min grid-cols-[repeat(auto-fill,minmax(76px,1fr))] gap-1.5">
                {shown.map((c) => {
                  const on = chosen === c.id
                  const used = inEdit.has(c.id)
                  const first = c.shots[0]
                  return (
                    <button key={c.id} type="button" data-clip={c.id}
                            draggable={!!first}
                            onDragStart={(e) => { if (first) { e.dataTransfer.setData(SHOT_MIME, first.id); e.dataTransfer.effectAllowed = 'copy' } }}
                            onClick={() => { setChosen(on ? null : c.id); if (!on) onPreview(c) }}
                            title={c.name}
                            className={cx('relative aspect-square select-none overflow-hidden rounded-[4px] bg-black outline-none',
                              on ? 'ring-2 ring-accent ring-offset-1 ring-offset-panel' : 'hover:ring-2 hover:ring-zinc-700')}>
                      {first && <img src={first.thumb} alt="" loading="lazy" draggable={false} className="size-full object-cover" />}
                      {used
                        ? <span aria-label="In the video" className="absolute right-1 top-1 grid size-4 place-items-center rounded-full bg-frost text-ink shadow-sm"><svg width="10" height="10" viewBox="0 0 16 16" aria-hidden><path d="M3.5 8.5l3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg></span>
                        : <>{!byHand && <span className="absolute inset-0 bg-[#5a1420]/45" />}{!byHand && <span className="absolute left-1 top-1 rounded-[3px] bg-[#7a1f2b] px-1 text-[12px] font-medium text-white">Out</span>}</>}
                      <span className="absolute bottom-1 right-1 rounded-[3px] bg-black/60 px-1 text-[12px] font-medium tabular-nums text-white">{dur(c.duration)}</span>
                    </button>
                  )
                })}
              </div>
            )}
        </div>

        {pick ? (
          <div className="flex shrink-0 flex-col gap-2 border-t border-line px-4 py-3">
            <div className="flex items-baseline gap-2">
              <span className="min-w-0 flex-1 truncate text-[14px] text-zinc-100">{pick.name}</span>
              <span className={cx('shrink-0 text-[13px]', inEdit.has(pick.id) ? 'text-accent' : byHand ? 'text-zinc-300' : 'text-rose-200')}>
                {inEdit.has(pick.id) ? 'In the video' : byHand ? 'Not in the video yet' : 'Left out'}</span>
            </div>
            {onAdd && (
              <Button variant={onMove ? 'secondary' : 'primary'} onClick={() => onAdd(pick)}
                      title="Put this clip on the timeline after the shot under the playhead">Add to the timeline</Button>
            )}
            {onMove && (
              <Button variant="primary" disabled={moving}
                      onClick={async () => {
                        setMoving(true)
                        try { await onMove(pick, !inEdit.has(pick.id)); setChosen(null) } finally { setMoving(false) }
                      }}>
                {moving ? 'Moving…' : `Move to ${inEdit.has(pick.id) ? 'Left out' : 'Kept'}`}
              </Button>
            )}
          </div>
        ) : null}
      </>}
    </section>
  )
}
