import { useEffect, useRef, useState } from 'react'
import { api, type LibraryLicence, type Song, type SongOptions } from '../api'
import type { Session } from '../types'
import { Button } from '../ui'

// The Music panel's three tools (2026-10-24): songs that fit to listen to
// and swap, VibeCut's own transition sounds, and a trending sound to cut to
// (it plays here; the export goes out without it, and the creator adds the
// same sound in the app when posting).
export function SongPicker({ session, onSession, note }: {
  session: Session; onSession: (s: Session, undoable?: boolean) => void; note: (m: string) => void
}) {
  const [o, setO] = useState<SongOptions | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [playing, setPlaying] = useState<string | null>(null)
  const [source, setSource] = useState('')
  const [trend, setTrend] = useState<{ id: string; stage: string; error: string | null } | null>(null)
  const audio = useRef<HTMLAudioElement>(null)
  const current = session.music?.id ?? null
  const guide = !!session.music?.guide

  useEffect(() => {
    let stop = false
    let timer: number | undefined
    const load = async () => {
      try {
        const r = await api.songs()
        if (stop) return
        setO(r)
        if (r.status === 'looking') timer = window.setTimeout(load, 1500)
      } catch { /* the panel stays as it was */ }
    }
    load()
    return () => { stop = true; window.clearTimeout(timer) }
  }, [current, session.board?.option])

  const play = (s: Song) => {
    const el = audio.current
    if (!el) return
    if (playing === s.id) { el.pause(); setPlaying(null); return }
    el.src = s.audio
    // start where it would sit under the video, so what's heard is what it'd be
    el.currentTime = s.in
    el.play().catch(() => {})
    setPlaying(s.id)
  }

  const swap = async (s: Song) => {
    setBusy(s.id)
    audio.current?.pause(); setPlaying(null)
    try { onSession(await api.swapSong(s.id), true) } catch (e) { note((e as Error).message) } finally { setBusy(null) }
  }

  const sounds = async (on: boolean) => {
    setBusy('sfx')
    try { onSession(await api.sfx(on), true) } catch (e) { note((e as Error).message) } finally { setBusy(null) }
  }

  const cutTo = async () => {
    if (!source.trim()) return
    try {
      let j = await api.trend(source.trim())
      setTrend(j)
      while (j.stage !== 'done' && j.stage !== 'error') {
        await new Promise((r) => setTimeout(r, 1000))
        const s = await api.trendStatus(j.id)
        j = s
        setTrend(s)
        if (s.session) onSession(s.session, s.stage === 'done')
      }
      if (j.stage === 'done') setSource('')
    } catch (e) { note((e as Error).message) }
  }

  if (!session.board) return null
  const list = o?.songs ?? []
  const sfxOn = (session.music?.sfx ?? 0) > 0
  const m = session.music
  const library = o?.library ?? { url: 'https://www.youtube.com/audiolibrary', tracks: 0 }

  return (
    <div className="space-y-5">
      <audio ref={audio} onEnded={() => setPlaying(null)} />

      {guide && m && (
        <section className="rounded-xl border border-accent/40 bg-raised px-3 py-2.5">
          <h4 className="font-serif text-[15px] text-zinc-100">Cut to a trending sound</h4>
          <p className="mt-1 text-[12px] leading-snug text-zinc-300 [overflow-wrap:anywhere]">
            The cuts are on the beat of <b className="font-medium">{m.title}</b>. It plays here so you can cut by ear.
            When you post, add the same sound in TikTok or Instagram, starting at <b className="font-medium tabular-nums">{clock(m.start_at ?? 0)}</b>.
          </p>
          <p className="mt-1 text-[11px] text-muted">It isn't in the exported file: trending sounds are licensed for use inside those apps.</p>
        </section>
      )}

      {m && (
        <section>
          <div className="flex items-baseline gap-2">
            <h4 className="font-serif text-[15px] text-zinc-100">Songs that fit</h4>
            {o?.status === 'ready' && list.length > 1 && (
              <span className="ml-auto text-[10px] text-muted">{o.rebuilds ? 'Picking one makes the video again on its beat' : 'Your cuts stay where they are'}</span>
            )}
          </div>
          {o?.status === 'looking' && <p className="mt-1.5 text-[11px] text-muted">Looking for songs that fit…</p>}
          {o?.status !== 'looking' && !list.length && (
            <p className="mt-1.5 text-[11px] text-muted">{o?.why ?? 'No other songs fit this edit yet.'}</p>
          )}
          <ol className="mt-2 space-y-2">
            {list.map((s) => (
              <li key={s.id} className="flex gap-2">
                <button type="button" onClick={() => play(s)} title={playing === s.id ? 'Stop' : 'Listen from where it would start'}
                        className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-md bg-zinc-800 text-zinc-100 hover:bg-zinc-700">
                  {playing === s.id ? <span className="block size-2 bg-current" />
                    : <span className="ml-0.5 block size-0 border-y-[4px] border-l-[7px] border-y-transparent border-l-current" />}
                </button>
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline gap-2">
                    <span className="truncate text-[12px] text-zinc-200" title={s.title}>{s.title}</span>
                    {s.in_use
                      ? <span className="ml-auto shrink-0 rounded bg-accent px-1.5 py-px text-[10px] text-accent-ink">Playing</span>
                      : <button type="button" disabled={!!busy} onClick={() => swap(s)}
                                className="ml-auto shrink-0 rounded border border-line px-1.5 py-px text-[10px] text-muted hover:text-zinc-200 disabled:opacity-40">
                          {busy === s.id ? '…' : 'Use this'}
                        </button>}
                  </div>
                  <p className="mt-0.5 text-[11px] leading-snug text-zinc-400">{s.why}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}

      {m?.yt_only && (
        <p className="rounded-lg border border-amber-300/30 bg-amber-300/10 px-3 py-2 text-[11px] leading-snug text-amber-100">
          {m.title} is from YouTube's Audio Library on its standard licence, which covers YouTube only. The Share box says so for TikTok and Instagram.
        </p>
      )}

      <LibraryDrop url={library.url} onSession={onSession} note={note} />

      {m && !guide && (
        <section className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            <h4 className="font-serif text-[15px] text-zinc-100">Transition sounds</h4>
            <p className="mt-0.5 text-[11px] leading-snug text-zinc-400">
              {sfxOn ? `On: ${session.music?.sfx} in this video. A whoosh where it swipes or zooms; on a short, a riser and a hit on the drop.`
                : 'A whoosh where the video swipes or zooms; on a short, a riser and a hit on the drop. VibeCut makes these sounds itself.'}
            </p>
          </div>
          <Button size="sm" aria-pressed={sfxOn} disabled={busy === 'sfx'} onClick={() => sounds(!sfxOn)}>
            {sfxOn ? 'Turn off' : 'Turn on'}
          </Button>
        </section>
      )}

      <section>
        <h4 className="font-serif text-[15px] text-zinc-100">{guide ? 'Another trending sound' : 'Cut to a trending sound'}</h4>
        <p className="mt-0.5 text-[11px] leading-snug text-zinc-400">
          {o?.can_link === false ? 'Pick the sound saved as a file' : 'Paste a TikTok, Reel or Short that uses the sound, or a saved file'}.
          The cuts go on its beat; you add the sound itself in the app when you post.
        </p>
        <div className="mt-2 flex gap-1.5">
          <input value={source} onChange={(e) => setSource(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') cutTo() }}
                 placeholder={o?.can_link === false ? '~/Music/sound.mp3' : 'https://www.tiktok.com/@…'}
                 className="min-w-0 flex-1 rounded-md border border-line bg-panel px-2 py-1 text-[12px] text-zinc-100 outline-none focus:border-zinc-500" />
          <Button size="sm" variant="primary" disabled={!source.trim() || (!!trend && trend.stage !== 'done' && trend.stage !== 'error')} onClick={cutTo}>
            Cut to it
          </Button>
        </div>
        {trend && trend.stage !== 'done' && (
          <p className={`mt-1 text-[11px] ${trend.stage === 'error' ? 'text-rose-300' : 'text-muted'}`}>
            {trend.stage === 'error' ? trend.error : trend.stage === 'fetching' ? 'Getting the sound…' : 'Finding its beat…'}
          </p>
        )}
        {o?.can_link === false && <p className="mt-1 text-[10px] text-muted">Links need yt-dlp on this Mac (brew install yt-dlp).</p>}
      </section>
    </div>
  )
}

// A song from YouTube's Audio Library (ytlib.py): the platforms' own
// libraries can't be fetched, so the creator opens YouTube's, downloads a
// song and drops it here; the licence is theirs to say, as the library
// shows it. Nothing is fetched from YouTube by VibeCut.
function LibraryDrop({ url, onSession, note }: {
  url: string; onSession: (s: Session, undoable?: boolean) => void; note: (m: string) => void
}) {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [creator, setCreator] = useState('')
  const [licence, setLicence] = useState<LibraryLicence>('standard')
  const [busy, setBusy] = useState(false)
  const [over, setOver] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const input = useRef<HTMLInputElement>(null)

  const take = (f: File | null | undefined) => {
    if (!f) return
    setErr(null)
    setFile(f)
    // the library names its downloads "Song Title - Artist.mp3"
    const stem = f.name.replace(/\.[^.]+$/, '')
    const i = stem.indexOf(' - ')
    setTitle(i > 0 ? stem.slice(0, i).trim() : stem.trim())
    setCreator(i > 0 ? stem.slice(i + 3).trim() : '')
  }

  const use = async () => {
    if (!file) return
    setBusy(true)
    setErr(null)
    try {
      onSession(await api.musicLibrary(file, title.trim(), creator.trim(), licence), true)
      setFile(null)
      note(`${title.trim() || file.name} is under the video.`)
    } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }

  return (
    <section>
      <h4 className="font-serif text-[15px] text-zinc-100">A song from YouTube's Audio Library</h4>
      <p className="mt-0.5 text-[11px] leading-snug text-zinc-400">
        TikTok's, Instagram's and CapCut's songs stay inside their apps, and YouTube's library has no door for other apps.
        So: open it, download a song, drop the file here.
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <a href={url} target="_blank" rel="noreferrer"
           className="rounded-md border border-line px-2.5 py-1 text-[12px] text-zinc-100 hover:bg-raised">Open the library ↗</a>
        <input ref={input} type="file" accept=".mp3,.m4a,.wav,.flac,.ogg,.aiff,audio/*" className="hidden"
               onChange={(e) => take(e.target.files?.[0])} />
        <button type="button" onClick={() => input.current?.click()}
                onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
                onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files?.[0]) }}
                className={`flex-1 rounded-md border border-dashed px-2.5 py-1 text-left text-[12px] ${over ? 'border-accent text-zinc-100' : 'border-line text-muted hover:text-zinc-200'}`}>
          {file ? file.name : 'Drop the downloaded file here, or choose it'}
        </button>
      </div>
      {file && (
        <div className="mt-2 space-y-1.5 rounded-lg border border-line bg-raised px-3 py-2">
          <div className="flex gap-1.5">
            <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Song"
                   className="min-w-0 flex-1 rounded-md border border-line bg-panel px-2 py-1 text-[12px] text-zinc-100 outline-none focus:border-zinc-500" />
            <input value={creator} onChange={(e) => setCreator(e.target.value)} placeholder="Artist"
                   className="min-w-0 flex-1 rounded-md border border-line bg-panel px-2 py-1 text-[12px] text-zinc-100 outline-none focus:border-zinc-500" />
          </div>
          <div className="flex flex-wrap gap-1.5 text-[11px]">
            {([['standard', 'Free to use · YouTube only'], ['cc-by', 'Creative Commons · credit written']] as [LibraryLicence, string][]).map(([k, label]) => (
              <button key={k} type="button" aria-pressed={licence === k} onClick={() => setLicence(k)}
                      className={`rounded-md border px-2 py-0.5 ${licence === k ? 'border-accent bg-accent/20 text-zinc-100' : 'border-line text-muted hover:text-zinc-200'}`}>
                {label}
              </button>
            ))}
          </div>
          <p className="text-[10px] leading-snug text-muted">
            {licence === 'standard'
              ? 'The library’s “Free to use” songs are licensed for YouTube. The Share box will say so for TikTok and Instagram.'
              : 'The library’s Creative Commons songs can go anywhere; the credit line YouTube asks for is added to the words you post with.'}
            {' '}The Licence column on the library page says which.
          </p>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="primary" disabled={busy} onClick={use}>{busy ? 'Reading…' : 'Use this'}</Button>
            <button type="button" onClick={() => setFile(null)} className="text-[11px] text-muted hover:text-zinc-200">Never mind</button>
          </div>
          {err && <p className="text-[11px] text-rose-300">{err}</p>}
        </div>
      )}
    </section>
  )
}

function clock(s: number) {
  const t = Math.max(0, Math.round(s))
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`
}
