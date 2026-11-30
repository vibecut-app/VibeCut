import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { dur } from '../format'
import type { Family, FamilyFull, Session, VersionCompare, VersionRow, VersionScene } from '../types'
import { ago, Button, Confirm, cx, Dialog, inputCls } from '../ui'
import { FRAME_WORDS } from '../versionStore'

// Versions of a video (backend versions.py): the same clips cut more than one way, so trying
// it shorter, in the other frame or with another look never risks the one she has. A version
// starts from this edit (or is made again from the clips); from there the two are separate.
// Compare says what differs in plain words and lets her watch them in turn from the same
// moment of the story. No scores: which is better is hers to say.

export type NewVersion = { name: string; start: 'same' | 'frame' | 'again'; before: number | null }
export type VersionsView = 'list' | 'new' | { compare: string } | { scenes: string }

const line = (v: VersionRow) => [v.seconds ? dur(v.seconds) : null, v.parts ? `${v.parts} scene${v.parts === 1 ? '' : 's'}` : null,
  v.exports ? `exported ${v.exports === 1 ? 'once' : `${v.exports} times`}` : null].filter(Boolean).join(' · ')

function Badge({ children }: { children: string }) {
  return <span className="rounded-md border border-line px-1.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider text-zinc-300">{children}</span>
}

function Pic({ src, className }: { src: string | null; className?: string }) {
  return (
    <div className={cx('overflow-hidden rounded-lg bg-black', className)}>
      {src ? <img src={src} alt="" className="size-full object-cover" /> : null}
    </div>
  )
}

/** The chip next to the video's name: which version this is, and the others one click away. */
export function VersionSwitcher({ family, onPick, onNew, onAll }: {
  family: Family; onPick: (id: string) => void; onNew: () => void; onAll: () => void
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false) }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('mousedown', away)
    window.addEventListener('keydown', esc)
    return () => { window.removeEventListener('mousedown', away); window.removeEventListener('keydown', esc) }
  }, [open])
  return (
    <div ref={box} className="relative shrink-0">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open}
              title="The versions of this video: switch, compare, or try another"
              className="flex max-w-[200px] items-center gap-1.5 rounded-full border border-line bg-panel px-3 py-1 font-serif text-[15px] text-zinc-100 hover:bg-raised">
        <span className="truncate">{family.name}</span>
        <span className="text-[12px] tabular-nums text-zinc-400">{family.versions.length}</span>
        <span className="text-[12px] text-zinc-400">▾</span>
      </button>
      {open && (
        <div role="menu" className="absolute left-0 top-10 z-40 w-72 rounded-xl border border-line bg-panel p-1.5 shadow-2xl shadow-black/60">
          {family.versions.map((v) => (
            <button key={v.id} type="button" role="menuitemradio" aria-checked={v.open}
                    onClick={() => { setOpen(false); if (!v.open) onPick(v.id) }}
                    className={cx('flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-left hover:bg-zinc-800', v.open && 'bg-raised')}>
              <Pic src={v.poster} className="h-9 w-14 shrink-0" />
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-1.5 font-serif text-[16px] text-zinc-100">
                  <span className="truncate">{v.name}</span>{v.main && <Badge>Main</Badge>}
                </span>
                <span className="block truncate text-[12px] tabular-nums text-zinc-400">{v.open ? 'You’re here' : line(v) || 'Not cut yet'}</span>
              </span>
            </button>
          ))}
          <div className="my-1 h-px bg-line" />
          <button type="button" role="menuitem" onClick={() => { setOpen(false); onNew() }}
                  className="block w-full rounded-lg px-3 py-1.5 text-left font-serif text-[16px] text-zinc-100 hover:bg-zinc-800">Try another version…</button>
          <button type="button" role="menuitem" onClick={() => { setOpen(false); onAll() }}
                  className="block w-full rounded-lg px-3 py-1.5 text-left font-serif text-[16px] text-zinc-100 hover:bg-zinc-800">Compare and manage versions…</button>
        </div>
      )}
    </div>
  )
}

/** While two versions are being watched in turn: which is on, the other one click away. */
export function CompareBar({ family, pair, onPick, onDetails, onDone }: {
  family: Family; pair: { a: string; b: string }
  onPick: (id: string) => void; onDetails: (other: string) => void; onDone: () => void
}) {
  const [cmp, setCmp] = useState<VersionCompare | null>(null)
  const here = family.versions.find((v) => v.open)
  const other = here?.id === pair.a ? pair.b : pair.a
  useEffect(() => {
    let live = true
    api.versionCompare(other).then((r) => live && setCmp(r), () => live && setCmp(null))
    return () => { live = false }
  }, [other, here?.id])
  const two = [pair.a, pair.b].map((id) => family.versions.find((v) => v.id === id)).filter((v): v is VersionRow => !!v)
  if (two.length < 2) return null
  return (
    <div className="mt-3 flex w-full max-w-[1100px] flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border border-line bg-panel px-3 py-2" role="group" aria-label="Comparing two versions">
      <span className="font-serif text-[15px] text-zinc-300">Comparing</span>
      <div className="flex overflow-hidden rounded-lg border border-line" role="radiogroup" aria-label="Which version is playing">
        {two.map((v) => (
          <button key={v.id} type="button" role="radio" aria-checked={v.open} onClick={() => { if (!v.open) onPick(v.id) }}
                  title={v.open ? 'Playing now' : `Switch to ${v.name} at this moment of the story`}
                  className={cx('max-w-[180px] truncate px-3 py-1.5 font-serif text-[15px]', v.open ? 'bg-accent text-black' : 'text-zinc-200 hover:bg-raised')}>
            {v.name}{v.seconds ? ` · ${dur(v.seconds)}` : ''}
          </button>
        ))}
      </div>
      <p className="min-w-0 flex-1 truncate font-serif text-[15px] text-zinc-200">
        {!cmp ? '' : cmp.same ? 'These two are the same edit so far.' : cmp.differences.slice(0, 2).map((d) => d.text).join(' ')}
        {cmp && cmp.differences.length > 2 ? ` And ${cmp.differences.length - 2} more.` : ''}
      </p>
      <Button size="sm" onClick={() => onDetails(other)}>What’s different</Button>
      <Button size="sm" variant="ghost" onClick={onDone}>Done comparing</Button>
    </div>
  )
}

export function Versions({ family, view, format, getTime, onView, onClose, onSwitch, onWatchBoth, onStart, onSession, onGone }: {
  family: Family
  view: VersionsView
  format: string | null             // this version's frame, for "made again in the other frame"
  getTime: () => number
  onView: (v: VersionsView) => void
  onClose: () => void
  onSwitch: (id: string) => void                       // open another version at this moment of the story
  onWatchBoth: (a: string, b: string) => void          // watch two in turn (CompareBar)
  onStart: (n: NewVersion) => Promise<void>            // make a new version
  onSession: (s: Session, undo?: boolean) => void      // this edit changed (a scene came across)
  onGone: (open: string) => void                       // the open version was deleted: the app moves to this one
}) {
  const [full, setFull] = useState<FamilyFull | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const load = () => api.versions().then(setFull, (e) => setError((e as Error).message))
  useEffect(() => { load() }, [family.versions.length, family.name]) // eslint-disable-line react-hooks/exhaustive-deps
  const rows = full?.versions ?? family.versions
  const here = rows.find((v) => v.open)
  const act = async (f: () => Promise<unknown>) => {
    if (busy) return
    setBusy(true); setError(null)
    try { await f() } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }

  // ---- a new version ---------------------------------------------------------
  const [name, setName] = useState('')
  const [start, setStart] = useState<NewVersion['start']>('same')
  const [before, setBefore] = useState<number | null>(null)
  const nameBox = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (view === 'new' && full && !name) { setName(full.suggest); window.setTimeout(() => nameBox.current?.select(), 0) }
  }, [view, full]) // eslint-disable-line react-hooks/exhaustive-deps
  const clean = name.trim().replace(/\s+/g, ' ')
  const taken = rows.some((v) => v.name.toLowerCase() === clean.toLowerCase())
  const other = format === 'wide' ? 'vertical' : 'wide'
  const STARTS: { key: NewVersion['start']; label: string; hint: string }[] = [
    { key: 'same', label: 'This edit, as it is', hint: 'A copy to change freely: every shot, caption and sound as now.' },
    { key: 'frame', label: `Made again, ${other}`, hint: `The same clips cut fresh for a ${other} frame${format ? ` (this one is ${FRAME_WORDS[format] ?? format})` : ''}. The two picks come next.` },
    { key: 'again', label: 'Made again, with another look or recipe', hint: 'Pick a look or a “Cut it like” recipe next; then it is made fresh from the same clips.' },
  ]

  // ---- rename, main, delete --------------------------------------------------
  const [renaming, setRenaming] = useState<{ id: string; name: string } | null>(null)
  const [removing, setRemoving] = useState<VersionRow | null>(null)
  const rename = () => act(async () => {
    if (!renaming) return
    setFull(await api.versionRename(renaming.id, renaming.name))
    setRenaming(null)
    onSession(await api.session())
  })
  const remove = (v: VersionRow) => act(async () => {
    setRemoving(null)
    const r = await api.versionDelete(v.id, v.original)
    if (v.open) { onGone(r.open); return }
    setFull(r.versions)
    onSession(r.session)
  })

  // ---- compare ---------------------------------------------------------------
  const cmpId = typeof view === 'object' && 'compare' in view ? view.compare : null
  const [cmp, setCmp] = useState<VersionCompare | null>(null)
  useEffect(() => {
    setCmp(null)
    if (!cmpId) return
    let live = true
    api.versionCompare(cmpId, getTime()).then((r) => live && setCmp(r), (e) => live && setError((e as Error).message))
    return () => { live = false }
  }, [cmpId]) // eslint-disable-line react-hooks/exhaustive-deps

  // ---- a scene from another version -------------------------------------------
  const fromId = typeof view === 'object' && 'scenes' in view ? view.scenes : null
  const [scenes, setScenes] = useState<{ from: string; scenes: VersionScene[] } | null>(null)
  const [brought, setBrought] = useState<string | null>(null)
  const readScenes = (id: string) => api.versionScenes(id).then(setScenes, (e) => setError((e as Error).message))
  useEffect(() => { setScenes(null); setBrought(null); if (fromId) readScenes(fromId) }, [fromId]) // eslint-disable-line react-hooks/exhaustive-deps
  const bring = (sc: VersionScene) => act(async () => {
    if (!fromId) return
    const s = await api.versionScene(fromId, sc.id)
    onSession(s, true)
    setBrought(sc.title)
    await readScenes(fromId)
  })

  const back = <Button variant="ghost" onClick={() => { setError(null); onView('list') }} disabled={busy}>All versions</Button>
  const err = error && <p className="mt-3 font-serif text-[14px] text-rose-300" role="alert">{error}</p>

  if (view === 'new') {
    return (
      <Dialog title="Try another version" onClose={onClose} busy={busy} width={520}
              sub={`The video you have${here ? ` (${here.name})` : ''} stays exactly as it is. The new one uses the same clips; nothing is copied.`}
              footer={<>
                {rows.length > 1 && back}
                <Button variant="ghost" onClick={onClose} disabled={busy}>Cancel</Button>
                <Button variant="primary" disabled={!clean || taken || busy}
                        onClick={() => act(() => onStart({ name: clean, start, before: start === 'same' ? before : null }))}>
                  {busy ? 'Making it…' : start === 'same' ? 'Make this version' : 'Next: the two picks'}
                </Button>
              </>}>
        <div className="space-y-4">
          <label className="block">
            <span className="font-serif text-[15px] text-zinc-200">Its name</span>
            <input ref={nameBox} value={name} maxLength={40} onChange={(e) => setName(e.target.value)} disabled={busy}
                   placeholder="Short, Cinematic, Without music…" className={`mt-1 font-serif text-[16px] ${inputCls}`} />
            {taken && <span className="mt-1 block font-serif text-[14px] text-amber-200">There’s already a version called “{clean}”.</span>}
          </label>
          <div role="radiogroup" aria-label="Start from">
            <span className="font-serif text-[15px] text-zinc-200">Start from</span>
            <div className="mt-1 space-y-2">
              {STARTS.map((o) => (
                <button key={o.key} type="button" role="radio" aria-checked={start === o.key} disabled={busy} onClick={() => setStart(o.key)}
                        className={cx('block w-full rounded-xl border px-3 py-2 text-left', start === o.key ? 'border-accent bg-raised' : 'border-line hover:bg-raised')}>
                  <span className="block font-serif text-[16px] text-zinc-100">{o.label}</span>
                  <span className="block font-serif text-[14px] leading-snug text-zinc-300">{o.hint}</span>
                </button>
              ))}
            </div>
          </div>
          {start === 'same' && (full?.steps.length ?? 0) > 1 && (
            <label className="block">
              <span className="font-serif text-[15px] text-zinc-200">As it is now, or as it was earlier</span>
              <select value={before ?? ''} disabled={busy} onChange={(e) => setBefore(e.target.value ? Number(e.target.value) : null)}
                      className={`mt-1 font-serif text-[15px] ${inputCls}`}>
                <option value="">As it is now</option>
                {[...(full?.steps ?? [])].reverse().slice(0, -1).map((s) => (
                  <option key={s.id} value={s.id}>As it was before “{s.text.length > 48 ? `${s.text.slice(0, 48)}…` : s.text}” ({ago(s.at)})</option>
                ))}
              </select>
            </label>
          )}
          {err}
        </div>
      </Dialog>
    )
  }

  if (cmpId) {
    const sides = cmp ? [cmp.a, cmp.b] : []
    return (
      <Dialog title={cmp ? `${cmp.a.name} and ${cmp.b.name}` : 'Comparing…'} onClose={onClose} busy={busy} width={720}
              sub="What differs between the two, read from the edits themselves. Which one is better is yours to say."
              footer={<>
                {back}
                <Button onClick={() => onView({ scenes: cmpId })} disabled={!cmp}>Bring a scene from {cmp?.b.name ?? 'it'}…</Button>
                <Button variant="primary" disabled={!cmp} onClick={() => cmp && onWatchBoth(cmp.a.id, cmp.b.id)}>Watch them in turn</Button>
              </>}>
        {!cmp ? !error && <p className="font-serif text-[15px] text-zinc-300">Reading both edits…</p> : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              {sides.map((s, i) => (
                <section key={s.id} className="min-w-0 rounded-xl border border-line p-2.5" aria-label={s.name}>
                  <Pic src={s.opening} className="aspect-video w-full" />
                  <h3 className="mt-2 flex items-center gap-2 truncate font-serif text-[18px] text-zinc-100">{s.name}{i === 0 && <Badge>Open now</Badge>}</h3>
                  <p className="font-serif text-[15px] tabular-nums text-zinc-300">{dur(s.seconds)} · {s.scenes} scene{s.scenes === 1 ? '' : 's'} · {s.shots} shot{s.shots === 1 ? '' : 's'}</p>
                  <div className="mt-2 flex gap-1 overflow-x-auto pb-1" aria-label={`The scenes of ${s.name}, in order`}>
                    {s.parts.map((p) => (
                      <figure key={p.id} className="w-16 shrink-0">
                        <Pic src={p.thumb} className="h-9 w-16" />
                        <figcaption className="mt-0.5 truncate text-[11px] text-zinc-300" title={p.title}>{p.title}</figcaption>
                      </figure>
                    ))}
                  </div>
                </section>
              ))}
            </div>
            <div>
              <h3 className="font-serif text-[16px] text-zinc-100">What’s different</h3>
              {cmp.same ? <p className="mt-1 font-serif text-[15px] text-zinc-300">Nothing yet: these two are the same edit so far.</p> : (
                <ul className="mt-1 list-disc space-y-0.5 pl-5 font-serif text-[15px] leading-snug text-zinc-200">
                  {cmp.differences.map((d) => <li key={d.what}>{d.text}</li>)}
                </ul>
              )}
            </div>
          </div>
        )}
        {err}
      </Dialog>
    )
  }

  if (fromId) {
    return (
      <Dialog title={`Bring a scene from ${scenes?.from ?? '…'}`} onClose={onClose} busy={busy} width={560}
              sub={`It comes into ${here?.name ?? 'this version'} as it is there: its shots, their trims and settings. Your captions, look and music here stay yours. One step, and Undo takes it back.`}
              footer={<>{back}<Button variant="primary" onClick={onClose} disabled={busy}>Done</Button></>}>
        {!scenes ? !error && <p className="font-serif text-[15px] text-zinc-300">Reading its scenes…</p> : (
          <ul className="space-y-2">
            {scenes.scenes.map((sc) => (
              <li key={sc.id} className="flex items-center gap-3 rounded-xl border border-line p-2">
                <Pic src={sc.thumb} className="h-12 w-20 shrink-0" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-serif text-[16px] text-zinc-100">{sc.title || 'Scene'}</p>
                  <p className="truncate font-serif text-[14px] tabular-nums text-zinc-300">
                    {sc.shots} shot{sc.shots === 1 ? '' : 's'} · {dur(sc.seconds)} · {sc.can ? (sc.replaces ? `takes the place of “${sc.replaces}” here` : 'not in this version yet') : sc.why}
                  </p>
                </div>
                <Button size="sm" disabled={!sc.can || busy} onClick={() => bring(sc)}>Bring it here</Button>
              </li>
            ))}
          </ul>
        )}
        {brought && <p className="mt-3 font-serif text-[15px] text-emerald-300" role="status">“{brought}” is here now. Undo takes it back.</p>}
        {err}
      </Dialog>
    )
  }

  return (
    <>
      <Dialog title="Versions of this video" onClose={onClose} busy={busy} width={600}
              sub="The same clips, cut more than one way. Changing one never changes another."
              footer={<>
                <Button variant="ghost" onClick={onClose} disabled={busy}>Close</Button>
                <Button variant="primary" onClick={() => { setError(null); onView('new') }} disabled={busy}>Try another version…</Button>
              </>}>
        <ul className="space-y-2">
          {rows.map((v) => (
            <li key={v.id} className={cx('rounded-xl border p-2.5', v.open ? 'border-accent/60 bg-raised' : 'border-line')}>
              <div className="flex items-center gap-3">
                <Pic src={v.poster} className="h-14 w-24 shrink-0" />
                <div className="min-w-0 flex-1">
                  {renaming?.id === v.id ? (
                    <input autoFocus value={renaming.name} maxLength={40} onChange={(e) => setRenaming({ id: v.id, name: e.target.value })}
                           onKeyDown={(e) => { if (e.key === 'Enter') rename(); if (e.key === 'Escape') setRenaming(null) }}
                           onBlur={() => (renaming.name.trim() && renaming.name.trim() !== v.name ? rename() : setRenaming(null))}
                           aria-label="This version’s name" className={`font-serif text-[16px] ${inputCls}`} />
                  ) : (
                    <p className="flex items-center gap-2 font-serif text-[18px] text-zinc-100">
                      <span className="truncate">{v.name}</span>
                      {v.main && <Badge>Main</Badge>}{v.open && <Badge>Open now</Badge>}
                    </p>
                  )}
                  <p className="truncate font-serif text-[14px] tabular-nums text-zinc-300">
                    {[line(v) || 'Not cut yet', v.from ? `from ${v.from}${v.before ? ', an earlier step' : ''}` : null, `changed ${ago(v.updated)}`].filter(Boolean).join(' · ')}
                  </p>
                </div>
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {!v.open && <Button size="sm" variant="primary" disabled={busy} onClick={() => onSwitch(v.id)}>Open</Button>}
                {!v.open && <Button size="sm" disabled={busy} onClick={() => { setError(null); onView({ compare: v.id }) }}>Compare with this one</Button>}
                {!v.open && <Button size="sm" disabled={busy} onClick={() => { setError(null); onView({ scenes: v.id }) }}>Bring a scene from it…</Button>}
                <Button size="sm" variant="ghost" disabled={busy} onClick={() => setRenaming({ id: v.id, name: v.name })}>Rename</Button>
                {!v.main && <Button size="sm" variant="ghost" disabled={busy} title="The one Home shows, opens and shares for this video"
                                    onClick={() => act(async () => { setFull(await api.versionMain(v.id)); onSession(await api.session()) })}>Use as the main version</Button>}
                {rows.length > 1 && <Button size="sm" variant="ghost" disabled={busy} className="text-rose-200" onClick={() => setRemoving(v)}>Delete…</Button>}
              </div>
            </li>
          ))}
        </ul>
        {err}
      </Dialog>
      {removing && (
        <Confirm title={removing.original ? 'Delete the Original?' : `Delete the version “${removing.name}”?`}
                 action={removing.original ? 'Delete the Original' : 'Delete this version'} danger onNo={() => setRemoving(null)} onYes={() => remove(removing)}
                 text={removing.original
                   ? <>This is the video the other versions were made from. They keep working without it, but it can’t be brought back. Your clips and any exported files stay where they are.</>
                   : <>Only this version goes: its edits and its history. Your clips, your other versions and any exported files stay where they are.</>} />
      )}
    </>
  )
}
