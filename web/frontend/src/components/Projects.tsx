import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import { fromDataTransfer, fromInput, handOff, handOffRefs, mergePicked, type Picked } from '../drop'
import { bytes, dur } from '../format'
import { loadProfile } from '../profile'
import { go } from '../router'
import { families } from '../versionStore'
import type { ExportJob, ProjectMeta } from '../types'
import { ago, Button, Confirm, cx, Dialog, Field, inputCls, Notice, Wordmark } from '../ui'
import { Mark } from './Landing'
import { SharePanel } from './SharePanel'

// Home: your library. Every video you're making, as its own picture, and one
// way to start the next (sarah's redesign brief, 2026-12-09: "a creative
// project library", one clear import action, real thumbnails in their own
// frame with the name, date and length under them, actions there when
// wanted and not piled on the picture). A new video still starts from its
// clips, not a name (sarah, 2026-10-06): pick or drop clips anywhere on the
// page, see what's picked, Create. It's named from the day it was filmed.

const STAGE_WORDS: Record<ProjectMeta['stage'], string> = {
  footage: 'Clips added', brief: 'Getting ready', cut: 'Getting ready', story: 'Editing', exported: 'Exported',
}

export function Projects() {
  const [list, setList] = useState<ProjectMeta[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [rename, setRename] = useState<ProjectMeta | null>(null)
  const [remove, setRemove] = useState<ProjectMeta | null>(null)
  const [sharing, setSharing] = useState<ProjectMeta | null>(null)
  const mine = (() => { try { return loadProfile(window.localStorage).profile.name.trim() } catch { return '' } })()
  const initial = mine.charAt(0).toUpperCase() || '·'
  // Home talks to the person (sarah: "hello, Sarah, like talk to the user")
  const hello = mine.split(/\s+/)[0]

  // Videos saved before Home showed them get their picture filled in the
  // background; ask again until that's done.
  const again = useRef<number | undefined>(undefined)
  const load = () => api.projects().then((r) => {
    setList(r.projects); setError(null)
    window.clearTimeout(again.current)
    if (r.filling) again.current = window.setTimeout(load, 2500)
  }).catch((e) => setError((e as Error).message))
  useEffect(() => { load(); return () => window.clearTimeout(again.current) }, [])

  const open = async (p: ProjectMeta) => {
    try { await api.openProject(p.id); go({ kind: 'project', id: p.id, view: 'story' }) }
    catch (e) { setError((e as Error).message) }
  }
  const [picked, setPicked] = useState<Picked[]>([])
  const [links, setLinks] = useState('')
  const [creating, setCreating] = useState(false)
  const create = async () => {
    if (!picked.length || creating) return
    setCreating(true)
    try {
      const r = await api.createProject('')
      handOff(picked)
      handOffRefs(links.split(/\s+/).map((x) => x.trim()).filter(Boolean))
      go({ kind: 'project', id: r.project.id, view: 'story' })
    } catch (e) { setError((e as Error).message); setCreating(false) }
  }
  const files = useRef<HTMLInputElement>(null)
  const folder = useRef<HTMLInputElement>(null)
  const pick = (fl: FileList | null) => { if (fl) setPicked((p) => mergePicked(p, fromInput(fl))) }

  // The whole page takes a drop, not just one box.
  const [dragging, setDragging] = useState(false)
  useEffect(() => {
    let depth = 0
    const isFiles = (e: DragEvent) => !!e.dataTransfer?.types.includes('Files')
    const enter = (e: DragEvent) => { if (isFiles(e)) { depth++; setDragging(true) } }
    const leave = (e: DragEvent) => { if (isFiles(e) && --depth <= 0) { depth = 0; setDragging(false) } }
    const over = (e: DragEvent) => { if (isFiles(e)) e.preventDefault() }
    const drop = async (e: DragEvent) => {
      if (!isFiles(e)) return
      e.preventDefault(); depth = 0; setDragging(false)
      const more = await fromDataTransfer(e.dataTransfer!)
      setPicked((p) => mergePicked(p, more))
    }
    window.addEventListener('dragenter', enter); window.addEventListener('dragleave', leave)
    window.addEventListener('dragover', over); window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragenter', enter); window.removeEventListener('dragleave', leave)
      window.removeEventListener('dragover', over); window.removeEventListener('drop', drop)
    }
  }, [])

  const fams = list ? families(list) : []
  const empty = list !== null && fams.length === 0
  return (
    <div className="relative flex h-full flex-col overflow-hidden bg-ink text-zinc-100">
      {/* A browser's picker takes clips or a folder, never both, so two buttons. */}
      <input ref={files} type="file" className="hidden" multiple accept=".mp4,.mov,video/mp4,video/quicktime"
             onChange={(e) => { pick(e.target.files); e.target.value = '' }} />
      {/* @ts-expect-error -- non-standard but supported everywhere that matters */}
      <input ref={folder} type="file" className="hidden" webkitdirectory="" multiple onChange={(e) => { pick(e.target.files); e.target.value = '' }} />

      <header className="flex h-12 shrink-0 items-center gap-2.5 border-b border-line bg-panel px-4">
        <Mark className="size-6" />
        <Wordmark />
        <div className="flex-1" />
        <button type="button" title="Your profile" aria-label="Your profile" onClick={() => go({ kind: 'profile' })}
                className="grid size-7 place-items-center rounded-full bg-zinc-800 text-[12px] font-semibold text-zinc-200 hover:bg-zinc-700">{initial}</button>
      </header>

      <main className="relative min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-[1240px] px-6 pb-16 pt-12 lg:px-10">
          <div className="flex flex-wrap items-end gap-x-8 gap-y-5">
            <h1 className="min-w-0 flex-1 font-display text-[44px] leading-[1.02] tracking-[-0.01em] text-zinc-100 lg:text-[56px]">
              {greeting(hello)}<br /><em className="text-zinc-400">What did you film?</em>
            </h1>
            {!picked.length && (
              <div className="flex shrink-0 gap-2 pb-2">
                <Button variant="primary" size="lg" onClick={() => files.current?.click()}><Plus />New video</Button>
                <Button variant="secondary" size="lg" onClick={() => folder.current?.click()}>Add a folder</Button>
              </div>
            )}
          </div>
          {error && <Notice tone="bad" className="mt-6">{error} <button type="button" className="underline" onClick={load}>Try again</button></Notice>}

          {picked.length > 0 && (
            <NewVideo picked={picked} creating={creating} links={links} onLinks={setLinks}
                    onMore={() => files.current?.click()}
                    onRemove={(i) => setPicked((p) => p.filter((_, k) => k !== i))}
                    onClear={() => { setPicked([]); setLinks('') }}
                    onCreate={create} />
          )}

          {list === null ? (
            <div className="mt-14 grid grid-cols-2 gap-x-5 gap-y-8 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5" aria-label="Loading your videos">
              {[0, 1, 2].map((i) => <div key={i} className="aspect-[9/16] rounded-lg bg-raised" />)}
            </div>
          ) : empty ? (
            !picked.length && (
              <button type="button" onClick={() => files.current?.click()}
                      className={cx('mt-12 flex h-56 w-full flex-col items-start justify-end rounded-xl border border-dashed p-8 text-left transition-colors',
                        dragging ? 'border-accent bg-selected' : 'border-zinc-700 hover:border-zinc-500 hover:bg-panel')}>
                <span className="text-[16px] font-semibold text-zinc-100">Drop your clips here</span>
                <span className="mt-1 text-[14px] text-zinc-400">A day, a trip, a weekend: VibeCut cuts it into a video you'd post. Clips stay on this computer.</span>
              </button>
            )
          ) : (
            <section className="mt-14" aria-labelledby="recent-title">
              <div className="flex items-baseline gap-2 border-b border-line pb-3">
                <h2 id="recent-title" className="text-[16px] font-semibold text-zinc-100">Your videos</h2>
                <span className="text-[13px] tabular-nums text-zinc-400">{fams.length}</span>
              </div>
              <div className="mt-6 grid grid-cols-2 gap-x-5 gap-y-8 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
                {fams.map(({ main: p, versions }) => (
                  <Card key={p.family ?? p.id} p={p} versions={versions} onOpen={() => open(p)} onOpenVersion={open} onShare={() => setSharing(p)}
                        onRename={() => setRename(p)} onDelete={() => setRemove(p)} />
                ))}
              </div>
            </section>
          )}
        </div>
      </main>

      {dragging && (
        <div className="pointer-events-none fixed inset-3 z-50 grid place-items-center rounded-xl border-2 border-dashed border-accent bg-selected/80">
          <span className="text-[18px] font-semibold text-accent">Drop to start a new video</span>
        </div>
      )}
      {sharing && <ShareVideo p={sharing} onClose={() => setSharing(null)} />}
      {rename && <RenameProject p={rename} onClose={() => setRename(null)} onDone={() => { setRename(null); load() }} />}
      {remove && (
        <Confirm title={`Delete “${remove.name}”?`} action={(remove.versions ?? 1) > 1 ? `Delete all ${remove.versions} versions` : 'Delete the project'} danger onNo={() => setRemove(null)}
                 text={<>{(remove.versions ?? 1) > 1 ? `This video has ${remove.versions} versions, and all of them go: ` : 'Only the project is removed: '}its story, its edits and its history. Your clips and any exported files stay exactly where they are.{(remove.versions ?? 1) > 1 ? ' To remove one version only, open the video and use its versions list.' : ''}</>}
                 onYes={async () => { try { await api.deleteProject(remove.id, true); setRemove(null); load() } catch (e) { setError((e as Error).message); setRemove(null) } }} />
      )}
    </div>
  )
}

const Plus = () => <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden><path d="M8 3v10M3 8h10" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /></svg>

// One video in the library: its picture upright and whole (the clearest of
// its opening shots at full size, or the cover the creator chose to post
// with), then its name, where it stands, its length and date underneath.
// The picture opens it; ⋯ holds Share, Rename and Delete. A video with
// versions (versions.py) shows the main one and names the others under it.
function Card({ p, versions, onOpen, onOpenVersion, onShare, onRename, onDelete }: {
  p: ProjectMeta; versions: ProjectMeta[]; onOpen: () => void; onOpenVersion: (v: ProjectMeta) => void
  onShare: () => void; onRename: () => void; onDelete: () => void
}) {
  const [menu, setMenu] = useState(false)
  const v = p.video ?? null
  // the next picture when one can't be read (a clip that has moved)
  const pics = [v?.chosen ? v.poster : null, p.picture, v?.poster, p.poster, p.cover].filter((x): x is string => !!x)
  const [miss, setMiss] = useState(0)
  useEffect(() => setMiss(0), [pics.join('|')])
  const pic = pics[miss] ?? null
  const seconds = v?.seconds ?? p.seconds ?? null
  const when = v?.at ? ago(v.at) : ago(p.updated)
  const many = versions.length > 1
  return (
    <article className="group relative min-w-0">
      <button type="button" onClick={onOpen} aria-label={`Open ${p.name}`}
              className="relative block aspect-[9/16] w-full overflow-hidden rounded-lg bg-zinc-800 transition-shadow duration-200 hover:shadow-lg hover:shadow-black/15">
        {pic ? <img src={pic} alt="" onError={() => setMiss((m) => m + 1)} className="absolute inset-0 size-full object-cover transition-transform duration-300 group-hover:scale-[1.015]" />
          : <span className="absolute inset-0 grid place-items-center text-[13px] text-zinc-400">{p.clips ? 'Reading clips…' : 'No clips yet'}</span>}
        {seconds ? <span className="absolute bottom-2 right-2 rounded-[4px] bg-black/60 px-1.5 py-0.5 text-[11.5px] font-medium tabular-nums text-white">{dur(seconds)}</span> : null}
      </button>
      <div className="mt-2.5 flex items-start gap-1">
        <div className="min-w-0 flex-1">
          <button type="button" onClick={onOpen} className="block max-w-full truncate text-left text-[14px] font-semibold text-zinc-100 hover:text-accent">{p.name}</button>
          <div className="mt-0.5 truncate text-[12.5px] text-zinc-400">
            {STAGE_WORDS[p.stage]} · {when}
          </div>
          {many && (
            <div className="mt-1 flex flex-wrap gap-x-2 text-[12.5px]" aria-label={`The ${versions.length} versions of ${p.name}`}>
              {versions.map((x) => (
                <button key={x.id} type="button" onClick={() => onOpenVersion(x)}
                        className={cx('truncate hover:underline', x.id === p.id ? 'text-zinc-200' : 'text-accent')}>{x.version ?? 'Original'}</button>
              ))}
            </div>
          )}
        </div>
        <div className="relative shrink-0">
          <button type="button" aria-label={`More for ${p.name}`} title="Share, rename or delete" aria-expanded={menu} onClick={() => setMenu((m) => !m)}
                  className="-mr-1 grid size-7 place-items-center rounded-md text-zinc-400 hover:bg-raised hover:text-zinc-100">
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden><circle cx="3.5" cy="8" r="1.3" fill="currentColor" /><circle cx="8" cy="8" r="1.3" fill="currentColor" /><circle cx="12.5" cy="8" r="1.3" fill="currentColor" /></svg>
          </button>
          {menu && (
            <div className="absolute right-0 top-8 z-10 w-40 rounded-lg border border-line bg-panel py-1 shadow-lg shadow-black/15" onMouseLeave={() => setMenu(false)}>
              {v && <button type="button" onClick={() => { setMenu(false); onShare() }} className="flex h-8 w-full items-center px-3 text-left text-[13px] text-zinc-100 hover:bg-raised">Share…</button>}
              <button type="button" onClick={() => { setMenu(false); onRename() }} className="flex h-8 w-full items-center px-3 text-left text-[13px] text-zinc-100 hover:bg-raised">Rename</button>
              <div className="my-1 h-px bg-line" />
              <button type="button" onClick={() => { setMenu(false); onDelete() }} className="flex h-8 w-full items-center px-3 text-left text-[13px] text-rose-300 hover:bg-rose-500/8">Delete…</button>
            </div>
          )}
        </div>
      </div>
    </article>
  )
}

// Share straight from Home: the video plays at the top so it's the right
// one, then the same Share box as after an export (download, Photos, the
// share sheet, each platform checked against the file).
function ShareVideo({ p, onClose }: { p: ProjectMeta; onClose: () => void }) {
  const [job, setJob] = useState<ExportJob | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.shareProject(p.id).then(setJob, (e) => setError((e as Error).message)) }, [p.id])
  const tall = !!job && job.size.h > job.size.w
  return (
    <Dialog title={`Share “${p.name}”`} onClose={onClose} width={520}>
      {job ? <>
        <video src={`/api/export/${job.id}/file`} poster={p.video?.poster} controls playsInline preload="metadata"
               className={cx('mx-auto block rounded-lg bg-black', tall ? 'h-[36vh] max-h-[340px]' : 'w-full')} />
        <SharePanel job={job} caption={p.name} />
      </> : error ? <Notice tone="bad">{error}</Notice>
        : <p className="text-[14px] text-zinc-200">Getting it ready…</p>}
    </Dialog>
  )
}

// What's picked for a new video, before it's made: the clips as a row of
// first frames (each removable), the optional reels to make it like, Create.
function NewVideo({ picked, creating, links, onLinks, onMore, onRemove, onClear, onCreate }: {
  picked: Picked[]; creating: boolean; links: string; onLinks: (s: string) => void
  onMore: () => void; onRemove: (i: number) => void; onClear: () => void; onCreate: () => void
}) {
  const hasLinks = links.trim().length > 0
  const [reels, setReels] = useState(hasLinks)
  const size = picked.reduce((n, p) => n + p.file.size, 0)
  return (
    <section aria-label="New video" className="mt-10 rounded-xl border border-line bg-panel p-5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h2 className="text-[16px] font-semibold text-zinc-100">New video</h2>
        <span className="text-[13px] tabular-nums text-zinc-400">{picked.length} clip{picked.length === 1 ? '' : 's'} · {bytes(size)}</span>
        <div className="flex-1" />
        <Button variant="ghost" onClick={onClear}>Cancel</Button>
        <Button variant="secondary" onClick={onMore}>Add more</Button>
        <Button variant="primary" disabled={creating} onClick={onCreate}>
          {creating ? 'Creating…' : hasLinks ? 'Make a short like it' : 'Create video'}
        </Button>
      </div>
      <Thumbs picked={picked} onRemove={onRemove} />
      {/* The front door for a short (plan step 4): paste the reels it should
          feel like, and the video is made in their style as soon as the
          clips are read -- their pace, length and music feel, never their frames. */}
      {reels ? (
        <div className="mt-4 max-w-[560px]">
          <label htmlFor="reel-links" className="text-[13px] font-medium text-zinc-200">Make it like a reel you love</label>
          <textarea id="reel-links" value={links} onChange={(e) => onLinks(e.target.value)} rows={hasLinks ? 3 : 2} spellCheck={false} autoFocus={!hasLinks}
                    placeholder="Paste one to three links (TikTok, Reels, Shorts) or files on this computer"
                    className={cx(inputCls, 'mt-1.5 resize-none')} />
          <p className="mt-1 text-[12.5px] text-zinc-400">Its pace, length and the feel of its music; nothing of its footage.</p>
        </div>
      ) : (
        <button type="button" onClick={() => setReels(true)} className="mt-4 text-[13px] text-accent hover:underline">Make it like a reel you love…</button>
      )}
    </section>
  )
}

// A first frame for each picked file, straight from the file in the browser:
// nothing is read by the app until Create.
function Thumbs({ picked, onRemove }: { picked: Picked[]; onRemove: (i: number) => void }) {
  // One URL per file for as long as it's picked: removing one doesn't reload the rest.
  const made = useRef(new Map<Picked, string>())
  const urls = useMemo(() => picked.map((p) => {
    let u = made.current.get(p)
    if (!u) { u = URL.createObjectURL(p.file); made.current.set(p, u) }
    return u
  }), [picked])
  useEffect(() => {
    for (const [p, u] of made.current) if (!picked.includes(p)) { URL.revokeObjectURL(u); made.current.delete(p) }
  }, [picked])
  useEffect(() => () => { for (const u of made.current.values()) URL.revokeObjectURL(u); made.current.clear() }, [])
  return (
    <div className="mt-4 grid max-h-[300px] grid-cols-[repeat(auto-fill,minmax(84px,1fr))] gap-1.5 overflow-y-auto">
      {picked.map((p, i) => (
        <div key={`${p.relpath}|${p.file.size}`} className="group relative aspect-[3/4] overflow-hidden rounded-md bg-zinc-800" title={p.file.name}>
          <video src={`${urls[i]}#t=0.3`} muted playsInline preload="metadata" className="size-full object-cover" />
          <button type="button" aria-label={`Remove ${p.file.name}`} onClick={() => onRemove(i)}
                  className="absolute right-1 top-1 grid size-5 place-items-center rounded-full bg-black/65 text-white hover:bg-black focus:opacity-100">
            <svg width="9" height="9" viewBox="0 0 16 16" aria-hidden><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" /></svg></button>
        </div>
      ))}
    </div>
  )
}

function RenameProject({ p, onClose, onDone }: { p: ProjectMeta; onClose: () => void; onDone: () => void }) {
  const [name, setName] = useState(p.name)
  const [error, setError] = useState('')
  const submit = async () => {
    try { await api.renameProject(p.id, name.trim()); onDone() } catch (e) { setError((e as Error).message) }
  }
  return (
    <Dialog title="Rename" onClose={onClose} width={420}
            footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" onClick={submit} disabled={!name.trim()}>Save</Button></>}>
      <form onSubmit={(e) => { e.preventDefault(); submit() }}>
        <Field label="Name"><input autoFocus value={name} onChange={(e) => setName(e.target.value)} maxLength={80} className={inputCls} /></Field>
        {error && <Notice tone="bad" className="mt-2">{error}</Notice>}
      </form>
    </Dialog>
  )
}

// Glad to see you, by the clock (sarah: "sound more enthusiastic"), then the
// question the page is for, in the landing page's italic turn.
function greeting(name: string, hour = new Date().getHours()): string {
  const part = hour >= 5 && hour < 12 ? 'Good morning' : hour >= 12 && hour < 18 ? 'Good afternoon' : 'Good evening'
  return name ? `${part}, ${name}.` : `${part}.`
}
