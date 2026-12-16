import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, type SampleInfo } from '../api'
import { track } from '../analytics'
import { ACCEPT, fromDataTransfer, fromInput, handOff, handOffPaths, handOffRefs, mergePicked, type Picked } from '../drop'
import { bytes, dur } from '../format'
import { loadProfile } from '../profile'
import { go } from '../router'
import { families } from '../versionStore'
import type { Capabilities, ExportJob, ProjectMeta } from '../types'
import { ago, Brackets, Button, Confirm, cx, Dialog, Field, inputCls, Notice, Wordmark } from '../ui'
import { Mark } from './Landing'
import { LittleFrames } from './LittleFrames'
import { SharePanel } from './SharePanel'

// Home: your studio (sarah, 2026-12-10, "Focal plane"): not a landing page.
// Your latest film, large and lit by its own picture, with the way back into
// it; one clear way to start the next; then every film you've made, as its
// own picture. No slogans, no feature cards: what is on the page is yours. A new video still starts from its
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
  // a copy on a server (the hosted beta): says where the clips go, offers a made-up shoot to try, and a way out
  const [caps, setCaps] = useState<Capabilities | null>(null)
  const hosted = !!caps?.hosted
  const [sampling, setSampling] = useState(false)
  const tryClips = async () => {
    if (sampling) return
    setSampling(true)
    try { const r = await api.sampleClips(); handOffPaths(r.paths); go({ kind: 'project', id: r.project.id, view: 'story' }) }
    catch (e) { setError((e as Error).message); setSampling(false) }
  }
  const load = () => api.projects().then((r) => {
    setCaps(r.capabilities)
    setList(r.projects); setError(null)
    window.clearTimeout(again.current)
    if (r.filling) again.current = window.setTimeout(load, 2500)
  }).catch((e) => setError((e as Error).message))
  useEffect(() => { load(); return () => window.clearTimeout(again.current) }, [])
  // Signed out (a visitor, or "?visitor"), the right side is never someone's
  // film: it's the little frames. Until that's known it stays empty, so a
  // visitor never glimpses the owner's picture.
  const [signedIn, setSignedIn] = useState<boolean | null>(null)
  useEffect(() => { api.resources().then((f) => setSignedIn(f.signed_in), () => setSignedIn(false)) }, [])

  // Try with sample footage (backend sample.py): offered only when this copy has a prepared set,
  // so the button never leads nowhere. It opens a project of the visitor's own, already cut.
  const [sample, setSample] = useState<SampleInfo | null>(null)
  const [opening, setOpening] = useState(false)
  useEffect(() => { api.sample().then(setSample, () => setSample({ ready: false, name: null, line: '', clips: 0, credits: [] })) }, [])
  const trySample = async () => {
    if (opening) return
    setOpening(true)
    track('start_chosen', { way: 'sample' })
    try { const r = await api.sampleOpen(); go({ kind: 'project', id: r.project.id, view: 'story' }) }
    catch (e) { setError((e as Error).message); setOpening(false); track('action_failed', { what: 'sample_open', status: (e as { status?: number }).status ?? 0 }) }
  }
  const seen = useRef(false)
  useEffect(() => {
    if (seen.current || list === null || signedIn === null || sample === null) return
    seen.current = true
    track('home_viewed', { films: signedIn ? list.length : 0, sample_ready: sample.ready, signed_in: signedIn })
  }, [list, signedIn, sample])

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
  // Read the list now: the input is reset right after, which empties the same
  // FileList, and React may run the updater only later (the picker then did nothing).
  const pick = (fl: FileList | null) => { if (fl) { const more = fromInput(fl); setPicked((p) => mergePicked(p, more)) } }
  // what was picked is shown below the hero: bring it into view
  const newRef = useRef<HTMLDivElement>(null)
  useEffect(() => { if (picked.length) newRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' }) }, [picked.length])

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
      if (more.length) track('start_chosen', { way: 'drop' })
      setPicked((p) => mergePicked(p, more))
    }
    window.addEventListener('dragenter', enter); window.addEventListener('dragleave', leave)
    window.addEventListener('dragover', over); window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragenter', enter); window.removeEventListener('dragleave', leave)
      window.removeEventListener('dragover', over); window.removeEventListener('drop', drop)
    }
  }, [])

  const fams = list ? families(list).sort((x, y) => y.main.updated - x.main.updated) : []
  const empty = list !== null && fams.length === 0
  // the newest film that has footage in it; an empty one waits in the list
  const latest = (fams.find((f) => f.main.clips > 0) ?? fams[0])?.main ?? null
  const newFilm = () => { track('start_chosen', { way: 'clips' }); files.current?.click() }
  return (
    <div className="relative flex h-full flex-col overflow-hidden bg-ink text-zinc-100">
      {/* A browser's picker takes clips or a folder, never both, so two buttons. */}
      <input ref={files} type="file" className="hidden" multiple accept={ACCEPT}
             onChange={(e) => { pick(e.target.files); e.target.value = '' }} />
      {/* @ts-expect-error -- non-standard but supported everywhere that matters */}
      <input ref={folder} type="file" className="hidden" webkitdirectory="" multiple onChange={(e) => { pick(e.target.files); e.target.value = '' }} />

      <main className="relative min-h-0 flex-1 overflow-y-auto">
        <header className="relative z-10 flex h-16 items-center gap-3 px-6 lg:px-10">
          <Mark className="h-5 w-6" />
          <Wordmark />
          <div className="flex-1" />
          {hosted && <button type="button" onClick={() => api.signOut()} className="h-8 rounded-md px-3 text-[14px] text-zinc-400 hover:text-zinc-50">Sign out</button>}
          <button type="button" onClick={() => go({ kind: 'style' })} className="h-8 rounded-md px-3 text-[14px] text-zinc-400 hover:text-zinc-50">Your style</button>
          <button type="button" title="Your profile" aria-label="Your profile" onClick={() => go({ kind: 'profile' })}
                  className="grid size-8 place-items-center rounded-full border border-zinc-700 text-[12px] font-medium text-zinc-200 hover:border-zinc-500">{initial}</button>
        </header>

        {/* signed out, the top says nothing of the owner: no name, no film, a general line */}
        <Studio hello={greeting(signedIn ? hello : '')} latest={signedIn ? latest : null} loading={list === null || signedIn === null} signedIn={signedIn}
                onOpen={signedIn && latest ? () => open(latest) : undefined} onNew={newFilm}
                onFolder={() => { track('start_chosen', { way: 'folder' }); folder.current?.click() }}
                sample={sample?.ready ? sample : null} opening={opening} onSample={trySample}
                limits={hosted ? caps?.limits ?? null : null} onClips={hosted && !sample?.ready ? tryClips : undefined} sampling={sampling} />

        {/* below the camcorder night, the paper: what's picked and every film, as taped prints */}
        <div className={cx((picked.length > 0 || !!error || signedIn === true) && 'paper min-h-[48vh] bg-paper pt-2')}>
        <div className="mx-auto max-w-[1360px] px-6 pb-16 lg:px-10">
          {error && <Notice tone="bad" className="mt-6">{error} <button type="button" className="underline" onClick={load}>Try again</button></Notice>}

          <div ref={newRef} />
          {picked.length > 0 && (
            <NewVideo picked={picked} creating={creating} links={links} onLinks={setLinks}
                    onMore={() => files.current?.click()}
                    onRemove={(i) => setPicked((p) => p.filter((_, k) => k !== i))}
                    onClear={() => { setPicked([]); setLinks('') }}
                    onCreate={create} />
          )}

          {/* signed out, the owner's films aren't listed */}
          {signedIn !== true ? null : list === null ? (
            <div className="mt-12 grid grid-cols-2 gap-x-5 gap-y-8 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6" aria-label="Loading your films">
              {[0, 1, 2].map((i) => <div key={i} className="aspect-[9/16] rounded-[3px] bg-panel" />)}
            </div>
          ) : empty ? (
            /* no films yet: a sticky note in the middle of the paper */
            picked.length > 0 ? null : (
            <div className="grid place-items-center py-16">
              <button type="button" onClick={newFilm} aria-label="Start your first project"
                      className="group relative flex size-[240px] -rotate-2 flex-col items-center justify-center gap-3 bg-[#f3da74] text-[#1d1c1a] shadow-[0_14px_30px_-12px_rgb(60_40_10/.45)] transition-transform duration-300 hover:-rotate-1 hover:scale-[1.03]">
                <span aria-hidden className="absolute -top-3 left-1/2 h-6 w-24 -translate-x-1/2 rotate-1 bg-[#f3c3cb]/85" />
                <svg aria-hidden viewBox="0 0 24 24" className="size-12" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"><path d="M12 4v16M4 12h16" /></svg>
                <span className="hand text-[30px] leading-tight">Start your first project?</span>
              </button>
            </div>
            )
          ) : (
            <section className="mt-12" aria-labelledby="recent-title">
              <h2 id="recent-title" className="label pt-2 text-[14px] text-accent">Your films · <span className="tabular-nums">{String(fams.length).padStart(2, '0')}</span></h2>
              <div className="mt-8 grid grid-cols-2 gap-x-7 gap-y-10 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6">
                <button type="button" onClick={newFilm}
                        className="group relative flex min-h-[240px] flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed border-zinc-700 text-zinc-300 transition-colors hover:border-zinc-500 hover:text-zinc-50">
                  <Plus big />
                  <span className="text-[14px] font-medium">New film</span>
                  <span className="text-[13px] text-zinc-500">or drop clips anywhere</span>
                </button>
                {fams.map(({ main: p, versions }, i) => (
                  <Card key={p.family ?? p.id} n={i} p={p} versions={versions} onOpen={() => open(p)} onOpenVersion={open} onShare={() => setSharing(p)}
                        onRename={() => setRename(p)} onDelete={() => setRemove(p)} />
                ))}
              </div>
            </section>
          )}
        </div>
        </div>
      </main>

      {dragging && (
        <div className="pointer-events-none fixed inset-0 z-50 grid place-items-center bg-ink/80">
          <span className="relative px-10 py-8 text-[20px] font-medium text-zinc-50"><Brackets className="text-accent [inset:0]" size={22} />Drop to start a new film</span>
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

const Plus = ({ big }: { big?: boolean }) => <svg width={big ? 22 : 14} height={big ? 22 : 14} viewBox="0 0 16 16" aria-hidden><path d="M8 3v10M3 8h10" fill="none" stroke="currentColor" strokeWidth={big ? 1.1 : 1.7} strokeLinecap="round" /></svg>

const STAGE_LINE: Record<ProjectMeta['stage'], (n: ReactNode) => ReactNode> = {
  footage: (n) => <>{n} has its clips. Its first cut is next.</>,
  brief: (n) => <>{n} is ready for its first cut.</>,
  cut: (n) => <>{n} is ready for its first cut.</>,
  story: (n) => <>Pick up {n} where you left it.</>,
  exported: (n) => <>{n} is finished and ready to share.</>,
}

// "00:00:48:00", the way the deck's camcorder counts
const timecode = (s: number) => {
  const t = Math.max(0, Math.round(s)), p = (n: number) => String(n).padStart(2, '0')
  return `${p(Math.floor(t / 3600))}:${p(Math.floor(t / 60) % 60)}:${p(t % 60)}:00`
}

// The deck's camcorder: thick corners, the red dot, a battery, the timecode
// over the picture. Pointer-transparent, drawn over whatever it frames.
function Camcorder({ seconds, state }: { seconds: number | null; state: string }) {
  const corner = 'absolute size-8 border-zinc-50 transition-all duration-300 ease-out'
  return (
    <span aria-hidden className="pointer-events-none absolute inset-0 text-white">
      <span className={cx(corner, 'left-3 top-3 border-l-[3px] border-t-[3px] group-hover:left-2 group-hover:top-2')} />
      <span className={cx(corner, 'right-3 top-3 border-r-[3px] border-t-[3px] group-hover:right-2 group-hover:top-2')} />
      <span className={cx(corner, 'bottom-3 left-3 border-b-[3px] border-l-[3px] group-hover:bottom-2 group-hover:left-2')} />
      <span className={cx(corner, 'bottom-3 right-3 border-b-[3px] border-r-[3px] group-hover:bottom-2 group-hover:right-2')} />
      <span className="label absolute left-7 top-7 flex items-center gap-2 text-[13px] [text-shadow:0_1px_6px_rgb(0_0_0/.6)]"><span className="size-2.5 rounded-full bg-rec" />{state}</span>
      <span className="absolute right-7 top-7 flex h-[16px] w-[32px] gap-[2px] rounded-[3px] border-2 border-blush p-[2px]"><i className="flex-1 bg-blush" /><i className="flex-1 bg-blush" /><i className="flex-1 bg-blush" /></span>
      {seconds ? <span className="label absolute bottom-7 left-7 text-[13px] tabular-nums [text-shadow:0_1px_6px_rgb(0_0_0/.6)]">{timecode(seconds)}</span> : null}
    </span>
  )
}

// The top of the studio: who it belongs to, the latest film shown large on
// a field of its own picture (blurred, dimmed: the footage lights the page),
// held in viewfinder brackets, and the two ways on: back into it, or a new one.
function Studio({ hello, latest, loading, signedIn, onOpen, onNew, onFolder, sample, opening, onSample, limits, onClips, sampling }: {
  hello: string; latest: ProjectMeta | null; loading: boolean; signedIn: boolean | null
  onOpen?: () => void; onNew: () => void; onFolder: () => void
  sample: SampleInfo | null; opening: boolean; onSample: () => void
  // the hosted beta: its limits (said under the buttons), and the made-up shoot to try it with
  limits?: Capabilities['limits']; onClips?: () => void; sampling?: boolean
}) {
  const v = latest?.video ?? null
  const pics = latest ? [v?.chosen ? v.poster : null, latest.picture, v?.poster, latest.poster, latest.cover].filter((x): x is string => !!x) : []
  const [miss, setMiss] = useState(0)
  useEffect(() => setMiss(0), [pics.join('|')])
  const pic = pics[miss] ?? null
  const seconds = v?.seconds ?? latest?.seconds ?? null
  const guest = signedIn === false
  const facts = latest ? [
    seconds ? dur(seconds) : null,
    latest.board?.parts ? `${latest.board.parts} scene${latest.board.parts === 1 ? '' : 's'}` : null,
    latest.clips ? `${latest.clips} clip${latest.clips === 1 ? '' : 's'}` : null,
    `edited ${ago(v?.at ?? latest.updated)}`,
  ].filter(Boolean) : []
  return (
    <section aria-label="Your studio" className="relative -mt-16 overflow-hidden pt-16">
      {/* the deck's warm glow, as if a lamp were on behind the camera */}
      <div aria-hidden className="pointer-events-none absolute -right-[12%] -top-[45%] aspect-square w-[min(70vw,1000px)] rounded-full bg-[radial-gradient(circle,rgb(214_140_80/.36),rgb(120_50_30/.14)_40%,transparent_70%)]" />
      <div className="relative mx-auto flex max-w-[1360px] items-center gap-10 px-6 pb-12 pt-10 lg:px-10">
        <div className="min-w-0 flex-1">
          <div className="label text-[14px] text-amber">{hello.replace(/\.$/, '')}</div>
          <h1 className="mt-4 max-w-[680px] font-display text-[56px] font-normal leading-[1] tracking-[-0.01em] text-zinc-50 lg:text-[76px]">
            {loading ? '\u00a0' : latest ? STAGE_LINE[latest.stage](<i>{latest.name}</i>) : <>What did you <i>film?</i></>}
          </h1>
          {latest ? (
            <p className="label mt-6 text-[14px] tracking-[0.08em] text-zinc-300">{facts.join(' · ')}</p>
          ) : !loading && (
            <p className="mt-5 max-w-[480px] text-[16px] leading-relaxed text-zinc-300">Drop the clips from a day, a trip or a weekend. VibeCut cuts them into a film you'd want to share. {limits ? 'Your clips are uploaded to this beta’s server so it can edit them. Only you can open them.' : 'Your clips stay on this computer.'}</p>
          )}
          <div className="mt-8 flex flex-wrap gap-3">
            {latest && onOpen && <Button variant="primary" size="lg" className="rotate-[-1.2deg] shadow-lg shadow-black/30 hover:rotate-0" onClick={onOpen}>{latest.stage === 'exported' ? `Open ${latest.name}` : 'Continue editing'}</Button>}
            {/* the two ways to start: your own clips, or a sample day that is already cut and yours to change */}
            <Button variant={latest ? 'secondary' : 'primary'} size="lg" className={latest ? undefined : 'rotate-[-1.2deg] shadow-lg shadow-black/30 hover:rotate-0'} onClick={onNew}><Plus />Start with my clips</Button>
            {sample && <Button variant="secondary" size="lg" onClick={onSample} disabled={opening}>{opening ? 'Opening the sample…' : 'Try with sample footage'}</Button>}
            <Button variant="ghost" size="lg" onClick={onFolder}>Add a folder</Button>
            {onClips && <Button variant="ghost" size="lg" onClick={onClips} disabled={sampling}>{sampling ? 'Getting sample clips…' : 'Try it with sample clips'}</Button>}
          </div>
          {limits && (
            <p className="mt-5 max-w-[520px] text-[14px] leading-relaxed text-zinc-300">
              Private beta: clips up to {limits.upload_mb} MB each, {limits.user_gb} GB in all, deleted {limits.keep_days} days after you were last here. Download what you make.
            </p>
          )}
          {sample && (
            <p className="mt-4 max-w-[560px] text-[14px] leading-relaxed text-zinc-300">
              No clips to hand? The sample{sample.name ? `, “${sample.name}”,` : ''} opens already cut: change it, make it again, export it.
              {sample.credits.length ? <span className="text-zinc-400"> Footage: {sample.credits.join(' · ')}</span> : null}
            </p>
          )}
        </div>
        {signedIn === null ? <div className="hidden h-[480px] w-[460px] shrink-0 md:block" /> : guest ? (
          <LittleFrames className="hidden h-[480px] w-[460px] shrink-0 md:block lg:mr-6" />
        ) : latest ? (
          <button type="button" onClick={onOpen} aria-label={`Open ${latest.name}`}
                  className="group relative hidden aspect-[4/5] w-[380px] shrink-0 text-zinc-50 md:block lg:mr-12">
            <span className="absolute inset-0 overflow-hidden rounded-md bg-zinc-900 shadow-2xl shadow-black/50">
              {pic ? <img src={pic} alt="" onError={() => setMiss((m) => m + 1)} className="size-full object-cover transition-transform duration-500 ease-out group-hover:scale-[1.02]" />
                : <span className="grid size-full place-items-center text-[14px] text-zinc-300">{latest.clips ? 'Reading clips…' : 'No clips yet'}</span>}
              <span className="absolute inset-0 bg-[linear-gradient(180deg,rgb(0_0_0/.28),transparent_28%,transparent_72%,rgb(0_0_0/.38))]" />
            </span>
            <Camcorder seconds={seconds} state={latest.stage === 'exported' ? 'Play' : 'Paused'} />
            <span className="label absolute -bottom-9 right-0 text-[13px] text-zinc-300">{latest.name}</span>
          </button>
        ) : !loading && (
          <button type="button" onClick={onNew}
                  className="group relative hidden h-[320px] w-[440px] shrink-0 flex-col items-center justify-center gap-3 rounded-md bg-panel/60 text-zinc-200 hover:text-zinc-50 md:flex lg:mr-10">
            <Camcorder seconds={null} state="Ready" />
            <Plus big />
            <span className="font-display text-[30px] italic">Drop your clips here</span>
          </button>
        )}
      </div>
    </section>
  )
}

// One video in the library: its picture upright and whole (the clearest of
// its opening shots at full size, or the cover the creator chose to post
// with), then its name, where it stands, its length and date underneath.
// The picture opens it; ⋯ holds Share, Rename and Delete. A video with
// versions (versions.py) shows the main one and names the others under it.
// a print's tilt and its tape, the same for a film every time it's shown
const TILT = [-1.4, 1.1, -0.7, 1.5, -1.1, 0.8]
function Card({ n, p, versions, onOpen, onOpenVersion, onShare, onRename, onDelete }: {
  n: number; p: ProjectMeta; versions: ProjectMeta[]; onOpen: () => void; onOpenVersion: (v: ProjectMeta) => void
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
    <article className="group relative min-w-0 bg-card p-2.5 pb-3 shadow-[0_14px_28px_rgb(60_40_30/.16)] transition-transform duration-300 hover:rotate-0"
             style={{ rotate: `${TILT[n % TILT.length]}deg` }}>
      {/* a strip of tape holding the print */}
      <span aria-hidden className={cx('absolute -top-3 left-1/2 z-[1] h-[22px] w-[76px] -translate-x-1/2 opacity-90', n % 2 ? 'bg-blush' : 'bg-sun')} style={{ rotate: `${-TILT[n % TILT.length] * 2}deg` }} />
      <button type="button" onClick={onOpen} aria-label={`Open ${p.name}`}
              className="relative block aspect-[9/14] w-full rounded-[2px] bg-zinc-900 text-white">
        <span className="absolute inset-0 overflow-hidden rounded-[2px]">
        {pic ? <img src={pic} alt="" onError={() => setMiss((m) => m + 1)} className="absolute inset-0 size-full object-cover transition-transform duration-300 group-hover:scale-[1.015]" />
          : <span className="absolute inset-0 grid place-items-center text-[13px] text-zinc-400">{p.clips ? 'Reading clips…' : 'No clips yet'}</span>}
        </span>
        {seconds ? <span className="mono absolute bottom-2 right-2 rounded-[3px] bg-black/60 px-1.5 py-0.5 text-[13px] tabular-nums text-white">{dur(seconds)}</span> : null}
      </button>
      <div className="mt-2.5 flex items-start gap-1">
        <div className="min-w-0 flex-1">
          <button type="button" onClick={onOpen} className="block max-w-full truncate text-left font-display text-[23px] leading-tight text-zinc-50 hover:text-accent">{p.name}</button>
          <div className="mt-0.5 truncate text-[13.5px] text-zinc-400">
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
    <section aria-label="New film" className="mt-8 rounded-[4px] border border-line bg-panel p-5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h2 className="text-[16px] font-medium text-zinc-50">New film</h2>
        <span className="text-[13px] tabular-nums text-zinc-400">{picked.length} clip{picked.length === 1 ? '' : 's'} · {bytes(size)}</span>
        <div className="flex-1" />
        <Button variant="ghost" onClick={onClear}>Cancel</Button>
        <Button variant="secondary" onClick={onMore}>Add more</Button>
        <Button variant="primary" disabled={creating} onClick={onCreate}>
          {creating ? 'Creating…' : hasLinks ? 'Make a short like it' : 'Create film'}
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
