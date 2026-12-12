import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, type AIState, type DirectorData, type DirectorFact, type DirectorMoment, type DirectorWant, type MakeJob } from '../api'
import { Button, cx, Spinner } from '../ui'
import type { SetupData } from './Setup'

// Story (the studio's first mode; the redesign of 2026-11-30). The talk
// about the footage is no longer a run of dialogs: the footage plays large,
// the conversation stays beside it, and every scene of the day sits in a
// strip underneath to be picked in any order. What was said turns into a
// story proposal made of the same scenes, each showing what it is for and
// who said so (her, or only suggested from the footage), editable by hand or
// by talking. The first cut can be made at any time. Everything here is the
// Director's own state (backend director.py), so leaving and coming back
// loses nothing; no model is involved unless she agreed a price for one.

export type Picks = { format: string; look: string; music: boolean; vibe: string | null; style: string | null }
type View = 'footage' | 'story'
type Mic = 'ready' | 'asking' | 'listening' | 'processing' | 'heard' | 'blocked' | 'none'

const MIME = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']
const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
const about = (s: number) => (s < 60 ? `about ${Math.max(1, Math.round(s))} s` : `about ${clock(s)}`)
const cents = (d: number) => (d < 0.01 ? 'under 1¢' : d < 1 ? `${Math.round(d * 100)}¢` : `$${d.toFixed(2)}`)
const EMPH: { id: 'highlight' | 'usual' | 'leave_out'; label: string }[] = [
  { id: 'highlight', label: 'The highlight' }, { id: 'usual', label: 'Part of the day' }, { id: 'leave_out', label: 'Leave out' },
]

export function StoryStudio({ locale, ai, made, onMake, onMore, onByHand, note, cut }: {
  locale: string
  /** skip the made cut: open an empty timeline and put the clips in by hand */
  onByHand?: () => void
  /** once there is a cut: the same scenes as they stand in it (Scenes.tsx), to reorder, rename and lock */
  cut?: ReactNode
  ai: AIState | null
  made: boolean
  /** make the first cut from the proposal as it stands; resolves when it has landed (or failed) */
  onMake: (p: Picks, tell: (job: MakeJob) => void) => Promise<void>
  /** every other choice (where you post, a vibe learnt from reels, AI planning at its price) */
  onMore: () => void
  note: (m: string) => void
}) {
  const [d, setD] = useState<DirectorData | null>(null)
  const [setup, setSetup] = useState<SetupData | null>(null)
  const [view, setView] = useState<View>('footage')
  const [sel, setSel] = useState<string | null>(null)        // the scene being looked at; null = the whole video
  const [whole, setWhole] = useState(false)                  // talking about the whole video, whatever is on screen
  const [text, setText] = useState('')
  const [audio, setAudio] = useState<string | null>(null)    // a recording just heard, waiting for her to send the words
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [picks, setPicks] = useState<Partial<Picks>>({})
  const [job, setJob] = useState<MakeJob | null>(null)
  const thread = useRef<HTMLDivElement>(null)

  useEffect(() => {
    api.director().then((r) => {
      setD(r)
      const next = r.moments.find((m) => m.recommended && m.state === 'open') ?? r.moments[0]
      setSel(next?.scene ?? null)
      if (r.facts.length || r.story) setView('story')        // coming back: the story so far first
    }, (e) => setError((e as Error).message))
    api.setup().then(setSetup, () => setSetup(null))
  }, [])

  const moments = d?.moments ?? []
  const m = moments.find((x) => x.scene === sel) ?? null
  const target = whole ? null : m
  const suggested = moments.find((x) => x.recommended && x.state === 'open' && x.scene !== sel) ?? null
  const reading = !!d?.talk_ai?.agreed && !!d.talk_ai.left

  const run = async (f: () => Promise<DirectorData>): Promise<DirectorData | null> => {
    setBusy(true); setError(null)
    try { const r = await f(); setD(r); if (r.note) note(r.note); return r } catch (e) { setError((e as Error).message); return null } finally { setBusy(false) }
  }
  useEffect(() => { thread.current?.scrollTo({ top: thread.current.scrollHeight, behavior: 'smooth' }) }, [d?.facts.length, d?.story?.text, sel, whole])

  // a new thing to talk about starts with an empty box
  const aim = (all: boolean) => { setWhole(all); setText(''); setAudio(null); setError(null) }
  const pick = (scene: string, show = true) => { setSel(scene); aim(false); if (show) setView('footage') }
  const send = async (chip: string | null = null) => {
    const said = text.trim()
    if (!said && !chip) return
    let r: DirectorData | null
    if (!target) r = await run(() => api.directorAnswer({ ask: null, text: said, audio }))
    else if (target.follow) r = await run(() => api.directorFollow(target.id, said))
    else r = await run(() => api.directorAnswer({ ask: target.id, text: said, chip, audio }))
    if (r) { setText(''); setAudio(null) }
  }
  const skip = async () => {
    if (!target) return
    const r = await run(() => (target.follow ? api.directorFollow(target.id, '') : api.directorSkip(target.id)))
    const next = r?.moments.find((x) => x.recommended && x.state === 'open')
    if (next) pick(next.scene)
  }

  // the picks the first cut is made with: hers when she touched one, else what the footage and last time suggest
  const style = setup?.styles?.find((s) => s.id === (picks.style !== undefined ? picks.style : setup.style ?? null)) ?? null
  const fmt = picks.format ?? setup?.format ?? 'tall'
  const look = picks.look ?? (style?.dress.look && setup?.looks.some((l) => l.id === style.dress.look) ? style.dress.look : null) ?? setup?.look ?? 'cozy'
  const music = picks.music ?? style?.dress.music ?? setup?.music ?? true
  const vibe = picks.vibe !== undefined ? picks.vibe : setup?.vibe ?? null
  const total = setup?.formats.find((f) => f.key === fmt)?.seconds ?? 60
  const aiPlans = !!ai?.available && !!ai.on
  const make = async () => {
    if (aiPlans) { onMore(); return }          // AI plans this edit: its price is shown and agreed in the picks, never here
    setJob({ id: '', stage: 'starting', line: 'Starting…', done: 0, total: 0, error: null, elapsed: 0 })
    await run(() => api.directorMode({ done: true }))
    try { await onMake({ format: fmt, look, music, vibe, style: style?.id ?? null }, setJob) } finally { setJob(null) }
  }

  if (!d) {
    return (
      <div className="grid h-full place-items-center bg-ink text-[14px] text-zinc-400">
        {error ? <span className="max-w-[40ch] text-center text-rose-300">{error}</span> : 'Looking through your clips…'}
      </div>
    )
  }

  return (
    <div className="grid h-full min-h-0 grid-cols-[minmax(0,1fr)_minmax(320px,380px)] bg-ink text-zinc-200">
      {/* the footage, or the story made of it */}
      <section className="flex min-h-0 min-w-0 flex-col">
        <div className="flex h-12 shrink-0 items-center gap-3 border-b border-line bg-panel px-4">
          <div role="tablist" aria-label="Show" className="flex rounded-md bg-raised p-0.5">
            {(['footage', 'story'] as View[]).map((v) => (
              <button key={v} type="button" role="tab" aria-selected={view === v} onClick={() => setView(v)}
                      className={cx('h-7 rounded-[5px] px-3 text-[13px] transition-colors', view === v ? 'bg-panel font-medium text-zinc-100 shadow-sm shadow-black/10' : 'text-zinc-400 hover:text-zinc-100')}>
                {v === 'footage' ? 'Scenes' : 'Story so far'}
              </button>
            ))}
          </div>
          <div className="flex-1" />
          {job ? (
            <span className="flex items-center gap-2 text-[13px] text-zinc-300" role="status">
              <Spinner />{job.line || 'Making your video…'}{job.total ? <span className="tabular-nums text-zinc-400">{job.done} of {job.total}</span> : null}
            </span>
          ) : (
            <>
              {!made && onByHand && (
                <Button variant="ghost" onClick={onByHand} title="Open an empty timeline and put your clips in yourself. Nothing is made for you.">Edit it myself</Button>
              )}
              <Button variant="ghost" onClick={onMore} title="The frame, the look, music, a vibe learnt from reels, AI planning at its price">More choices</Button>
              <Button variant="primary" onClick={make} disabled={busy}>
                {made ? 'Make it again' : 'Create first cut'}
              </Button>
            </>
          )}
        </div>

        {view === 'footage' ? (
          <>
            <div className="min-h-0 flex-1">
              {m ? <Stage key={m.scene} m={m} /> : <div className="grid h-full place-items-center bg-canvas text-[13px] text-zinc-400">No footage to show yet.</div>}
            </div>
            <Strip moments={moments} sel={sel} suggested={suggested?.scene ?? null} onPick={(s) => pick(s)} />
          </>
        ) : (
          <Proposal cut={cut} d={d} setup={setup} total={total} busy={busy} fmt={fmt} look={look} music={music} vibe={vibe} style={style?.id ?? null}
                    onPicks={(p) => setPicks((x) => ({ ...x, ...p }))} onPreview={(s) => pick(s)} onTalk={(s) => { pick(s, false) }}
                    onWhole={() => aim(true)} run={run} />
        )}
      </section>

      {/* the conversation, always there */}
      <aside className="flex min-h-0 flex-col border-l border-line bg-panel">
        <div ref={thread} className="min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-4">
          <Says>{d.opening}</Says>
          {d.story && <Said tag="About the whole video" onForget={() => run(() => api.directorAnswer({ ask: null, text: '' }))}>{d.story.text}</Said>}
          {d.story && d.wants.filter((w) => w.fact === 'story').map((w) => <WantSays key={w.what} w={w} busy={busy} run={run} />)}
          {d.facts.map((f) => <Exchange key={f.id} f={f} wants={d.wants.filter((w) => w.fact === f.id)} moment={moments.find((x) => x.id === f.ask) ?? null} busy={busy} run={run} onPick={pick} />)}
          {d.wants.filter((w) => !(w.fact === 'story' && d.story) && !d.facts.some((f) => f.id === w.fact)).map((w) => (
            <div key={w.what} className="space-y-2">
              {w.text && <Said tag="About the whole video">{w.text}</Said>}
              <WantSays w={w} busy={busy} run={run} />
            </div>
          ))}
          {!target && !d.story && <Says>Tell me what happened, the way you’d tell a friend. A sentence is plenty.</Says>}
          {target && target.fact && !target.follow && suggested && (
            <Says>
              Next I’d look at <button type="button" className="underline decoration-accent underline-offset-2 hover:text-zinc-100" onClick={() => pick(suggested.scene)}>{suggested.title.toLowerCase()}{suggested.time ? ` at ${suggested.time}` : ''}</button>.
              Or pick any moment, or make the cut whenever you like.
            </Says>
          )}
          {d.will.length > 0 && (
            <button type="button" onClick={() => setView('story')} className="block w-full border-l-2 border-accent/50 py-0.5 pl-3 text-left">
              <span className="text-[12.5px] font-medium text-zinc-300">What this changes</span>
              <span className="mt-0.5 block text-[13px] leading-snug text-zinc-200">{d.will[0]}{d.will.length > 1 ? ` And ${d.will.length - 1} more.` : ''}</span>
              <span className="mt-1 block text-[12.5px] text-accent hover:underline">See the story so far</span>
            </button>
          )}
        </div>

        <div className="shrink-0 border-t border-line px-4 pb-4 pt-4">
          {/* one question at a time, with its answers right under it */}
          {target && (!target.fact || target.follow) && (
            <div className="mb-3">
              <div className="flex items-baseline gap-2 text-[12.5px] text-zinc-400">
                <button type="button" onClick={() => pick(target.scene)} className="truncate hover:text-zinc-100">{target.title}{target.time ? ` · ${target.time}` : ''}</button>
                {target.follow && <span className="rounded-[4px] bg-raised px-1 text-[11.5px]" title="This question was written by AI from what you said">AI</span>}
                {!target.follow && target.state !== 'answered' && (
                  <button type="button" onClick={skip} disabled={busy} className="ml-auto shrink-0 hover:text-zinc-100">Skip</button>
                )}
              </div>
              <p className="mt-1 text-[15px] font-semibold leading-snug text-zinc-100">{target.follow ?? target.question}</p>
              {!target.follow && <p className="mt-1 text-[12.5px] leading-snug text-zinc-400">{target.why.charAt(0).toUpperCase() + target.why.slice(1)}.</p>}
              {!target.follow && (
                <div className="mt-2.5 flex flex-wrap gap-1.5" role="group" aria-label="Suggested answers">
                  {target.chips.map((c) => (
                    <button key={c.id} type="button" disabled={busy} onClick={() => send(c.id)}
                            className="h-8 rounded-md border border-line bg-panel px-3 text-[13px] text-zinc-100 transition-colors hover:border-accent/50 hover:bg-selected disabled:opacity-40">{c.label}</button>
                  ))}
                </div>
              )}
            </div>
          )}
          <div className="mb-2 flex items-center gap-2 text-[12.5px]">
            <span className="text-zinc-400">About</span>
            <div className="flex min-w-0 rounded-md bg-raised p-0.5">
              <button type="button" aria-pressed={!whole} onClick={() => aim(false)} disabled={!m}
                      className={cx('h-6 max-w-[10rem] truncate rounded-[5px] px-2', !whole && m ? 'bg-panel font-medium text-zinc-100 shadow-sm shadow-black/10' : 'text-zinc-400 hover:text-zinc-100')}>
                {m ? m.title : 'A moment'}
              </button>
              <button type="button" aria-pressed={whole || !m} onClick={() => aim(true)}
                      className={cx('h-6 rounded-[5px] px-2', whole || !m ? 'bg-panel font-medium text-zinc-100 shadow-sm shadow-black/10' : 'text-zinc-400 hover:text-zinc-100')}>
                The whole video
              </button>
            </div>
          </div>
          <div className="flex items-end gap-2 rounded-lg border border-line bg-panel p-1.5 focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/15">
            <textarea value={text} rows={2} onChange={(e) => { setText(e.target.value); if (!e.target.value.trim()) setAudio(null) }}
                      onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
                      aria-label="Your answer"
                      placeholder={target?.follow ? 'In your words, or skip it' : target ? (target.hints[0] ?? 'Or say it in your own words') : 'Tell the story in a sentence or two'}
                      className="min-h-0 w-full resize-none bg-transparent px-1.5 py-1 text-[14px] leading-snug text-zinc-100 outline-none placeholder:text-zinc-500" />
            <Voice locale={locale} canHear={d.can_hear} busy={busy} onHeard={(r) => { setText(r.text); setAudio(r.audio) }} />
            <Button variant="primary" onClick={() => send()} disabled={busy || !text.trim()} className="shrink-0">
              {busy && reading ? 'Reading…' : 'Send'}
            </Button>
          </div>
          {audio && <p className="mt-1.5 text-[12.5px] text-zinc-300">That’s what I heard. Fix any word that’s wrong, then send.</p>}
          {error && <p className="mt-1.5 text-[12.5px] text-amber-200" role="alert">{error}</p>}
          <Fine d={d} />
        </div>
      </aside>
    </div>
  )
}

/** What costs, what leaves the computer and what is kept: there, one click away, not in the way. */
function Fine({ d }: { d: DirectorData }) {
  const [open, setOpen] = useState(false)
  const t = d.talk_ai
  return (
    <div className="mt-2 text-[12px] text-zinc-400">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="hover:text-zinc-200">
        {t?.agreed ? `AI is reading this talk · ${cents(t.spent)} of ${cents(t.ok ?? 0)}` : 'Private to this computer'} {open ? '▴' : '▾'}
      </button>
      {open && (
        <p className="mt-1 leading-snug">
          {t?.agreed
            ? `Your words go to ${t.model} as text; no picture and no recording does. A tap alone is never sent. `
            : t ? 'AI is on but not reading this talk: a short list of words reads your answers, free. Turn it on for a talk under More choices. '
              : 'A short list of words reads your answers, free; nothing you say leaves this computer. '}
          A spoken answer is heard on this computer and is never in the video unless you tick it under that answer.
        </p>
      )}
    </div>
  )
}

function Says({ children, tag, why, ai }: { children: ReactNode; tag?: string; why?: string; ai?: boolean }) {
  return (
    <div className="max-w-[94%]">
      {tag && <div className="mb-1 flex items-center gap-2 text-[12px] text-zinc-400">{tag}
        {ai && <span className="rounded-[4px] bg-raised px-1 text-[11.5px]" title="This question was written by AI from what you said">AI</span>}</div>}
      <p className="text-[14px] leading-relaxed text-zinc-100">{children}</p>
      {why && <p className="mt-1 text-[12.5px] text-zinc-400">{why}</p>}
    </div>
  )
}

function Said({ children, tag, onForget }: { children: ReactNode; tag?: string; onForget?: () => void }) {
  return (
    <div className="ml-auto max-w-[88%]">
      {tag && <div className="mb-1 text-right text-[12px] text-zinc-400">{tag}</div>}
      <div className="rounded-lg bg-selected px-3 py-2 text-[14px] leading-snug text-zinc-100">{children}</div>
      {onForget && <button type="button" onClick={onForget} className="mt-1 block w-full text-right text-[12px] text-zinc-400 hover:text-rose-300">Forget</button>}
    </div>
  )
}

/** What she said about the whole video, said straight back, with a way to say it was misread. */
function WantSays({ w, busy, run }: { w: DirectorWant; busy: boolean; run: (g: () => Promise<DirectorData>) => Promise<DirectorData | null> }) {
  return (
    <div className="space-y-1">
      <Says>{w.says}</Says>
      <button type="button" className="text-[12px] text-zinc-400 underline hover:text-zinc-200" disabled={busy}
              onClick={() => run(() => api.directorUnwant(w.what))}>Not what I meant</button>
    </div>
  )
}

/** One thing she said, with the question it answered and what was made of it. */
function Exchange({ f, wants, moment, busy, run, onPick }: {
  f: DirectorFact; wants: DirectorWant[]; moment: DirectorMoment | null; busy: boolean
  run: (g: () => Promise<DirectorData>) => Promise<DirectorData | null>; onPick: (scene: string) => void
}) {
  const tags = [f.means.leave_out ? 'left out' : null, f.means.highlight && !f.means.leave_out ? 'the highlight' : null,
    f.means.ending === 'quiet' ? 'a quiet ending' : f.means.ending === 'say' ? 'you’ll say something' : null].filter(Boolean) as string[]
  const chip = moment?.chips.find((c) => c.id === f.chip)?.label
  return (
    <div className="space-y-2">
      <button type="button" onClick={() => onPick(f.scene)} className="flex max-w-[92%] items-center gap-2 text-left" title="Show this moment">
        {moment && <img src={moment.thumb} alt="" className="h-8 w-12 shrink-0 rounded-[4px] bg-black object-cover" />}
        <span className="min-w-0">
          <span className="block truncate text-[12px] text-zinc-400">{f.title}{f.time ? ` · ${f.time}` : ''}</span>
          {moment && f.kind !== 'story' && <span className="block truncate text-[13px] text-zinc-200">{moment.question}</span>}
        </span>
      </button>
      <Said onForget={busy ? undefined : () => run(() => api.directorDrop(f.id))}>
        {f.text || (chip ? chip : f.kind === 'story' ? 'From the story you told.' : tags.length ? `Marked as ${tags.join(' and ')}.` : 'A tap, no words.')}
      </Said>
      {wants.map((w) => <WantSays key={w.what} w={w} busy={busy} run={run} />)}
      {f.does && !f.want && tags.length === 0 && <Says>{f.does}</Says>}
      {f.more.map((x) => (
        <div key={x.q} className="space-y-2">
          <Says ai tag={f.title}>{x.q}</Says>
          <Said>{x.text}</Said>
        </div>
      ))}
      {(f.read === 'rules' || f.read === 'ai') && tags.length > 0 && (
        <p className="text-right text-[12px] text-zinc-400">
          {f.read === 'ai' ? 'AI took' : 'I took'} that as {tags.join(' and ')}.{' '}
          <button type="button" className="underline hover:text-zinc-200" disabled={busy} onClick={() => run(() => api.directorFact(f.id, { means: f.means }))}>Yes</button>{' · '}
          <button type="button" className="underline hover:text-zinc-200" disabled={busy} onClick={() => run(() => api.directorFact(f.id, { means: {} }))}>Not what I meant</button>
        </p>
      )}
      {f.line && f.line !== f.text && !f.means.leave_out && !f.voice?.use && (
        <p className="text-right text-[12px] text-zinc-400">
          For the screen, AI picked your words “{f.line}”.{' '}
          <button type="button" className="underline hover:text-zinc-200" disabled={busy} onClick={() => run(() => api.directorFact(f.id, { line: '' }))}>Don’t use them</button>
        </p>
      )}
      {f.voice && (
        <label className="ml-auto flex max-w-[88%] items-start gap-2 text-[12px] leading-snug text-zinc-300">
          <input type="checkbox" className="mt-0.5" checked={f.voice.use} disabled={busy || !!f.means.leave_out}
                 onChange={(e) => run(() => api.directorFact(f.id, { use_voice: e.target.checked }))} />
          <span>Play my own voice saying this in the video ({f.voice.seconds.toFixed(1)} s). Unticked, the recording stays here and is never in the video.</span>
        </label>
      )}
    </div>
  )
}

/** The footage itself, large: the clip of the moment, playing the seconds in question on a loop until she scrubs away. */
function Stage({ m }: { m: DirectorMoment }) {
  const video = useRef<HTMLVideoElement>(null)
  const [t, setT] = useState(m.t0)
  const [dur, setDur] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [sound, setSound] = useState(false)
  const [loop, setLoop] = useState(true)        // stay on the seconds being asked about
  const replay = () => { const v = video.current; if (!v) return; setLoop(true); v.currentTime = m.t0; v.play().catch(() => {}) }
  const seek = (x: number) => {
    const v = video.current
    if (!v) return
    v.currentTime = x
    setT(x)
    setLoop(x >= m.t0 - 0.05 && x <= m.t1)      // scrubbed away from the moment: the whole clip plays
  }
  const pct = (x: number) => `${dur ? Math.min(100, Math.max(0, (x / dur) * 100)) : 0}%`
  return (
    <div className="on-video relative h-full min-h-0 overflow-hidden bg-canvas">
      <video ref={video} src={m.video} poster={m.thumb} muted={!sound} playsInline preload="auto"
             onLoadedMetadata={(e) => { setDur(e.currentTarget.duration || 0); e.currentTarget.currentTime = m.t0; e.currentTarget.play().catch(() => {}) }}
             onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
             onTimeUpdate={(e) => { const v = e.currentTarget; if (loop && v.currentTime >= m.t1) v.currentTime = m.t0; setT(v.currentTime) }}
             onEnded={(e) => { e.currentTarget.currentTime = loop ? m.t0 : 0; if (loop) e.currentTarget.play().catch(() => {}) }}
             onClick={(e) => { const v = e.currentTarget; if (v.paused) v.play().catch(() => {}); else v.pause() }}
             className="h-full w-full cursor-pointer object-contain" />
      <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 to-transparent px-4 pb-3 pt-10">
        <div className="mb-1 flex items-baseline gap-2">
          <span className="text-[15px] font-medium text-zinc-100">{m.title}</span>
          <span className="text-[12px] text-zinc-300">{[m.time, m.place].filter(Boolean).join(' · ')}</span>
        </div>
        <div className="relative h-5">
          <div className="absolute inset-x-0 top-2 h-1 rounded-full bg-white/20" />
          <div className="absolute top-2 h-1 rounded-full bg-[#b9d8f4]/60" style={{ left: pct(m.t0), width: `calc(${pct(m.t1)} - ${pct(m.t0)})` }} title="The seconds this is about" />
          <div className="absolute top-2 h-1 rounded-full bg-white/80" style={{ width: pct(t) }} />
          <input type="range" min={0} max={dur || 1} step={0.05} value={Math.min(t, dur || 1)} aria-label="Scrub through this clip"
                 onChange={(e) => seek(Number(e.target.value))} className="absolute inset-0 w-full cursor-pointer opacity-0" />
        </div>
        <div className="mt-1 flex items-center gap-3 text-[12px] text-zinc-200">
          <button type="button" onClick={() => { const v = video.current; if (!v) return; if (v.paused) v.play().catch(() => {}); else v.pause() }}
                  className="h-7 rounded-md bg-white/10 px-2.5 hover:bg-white/20">{playing ? 'Pause' : 'Play'}</button>
          <button type="button" onClick={replay} className="h-7 rounded-md bg-white/10 px-2.5 hover:bg-white/20">Replay the moment</button>
          <span className="tabular-nums">{clock(t)} / {clock(dur)}</span>
          <span className="text-zinc-400">{loop ? `on ${clock(m.t0)}–${clock(m.t1)}` : 'the whole clip'}</span>
          <div className="flex-1" />
          <button type="button" aria-pressed={sound} onClick={() => setSound(!sound)} className="h-7 rounded-md bg-white/10 px-2.5 hover:bg-white/20">
            {sound ? 'Sound on' : 'Sound off'}
          </button>
        </div>
      </div>
    </div>
  )
}

/** Every scene of the day, to pick in any order. */
function Strip({ moments, sel, suggested, onPick }: { moments: DirectorMoment[]; sel: string | null; suggested: string | null; onPick: (scene: string) => void }) {
  return (
    <div className="flex shrink-0 gap-2 overflow-x-auto border-t border-line bg-panel px-4 py-3" role="listbox" aria-label="Scenes of the day">
      {moments.map((x) => (
        <button key={x.scene} type="button" role="option" aria-selected={sel === x.scene} onClick={() => onPick(x.scene)}
                className={cx('group w-[124px] shrink-0 text-left', x.emphasis === 'leave_out' && 'opacity-55')}>
          <span className={cx('relative block overflow-hidden rounded-md ring-offset-2 ring-offset-panel', sel === x.scene ? 'ring-2 ring-accent' : 'group-hover:ring-2 group-hover:ring-zinc-700')}>
            <img src={x.thumb} alt="" className="aspect-video w-full bg-black object-cover" />
            {x.emphasis === 'highlight' && <span className="absolute left-1 top-1 rounded-[4px] bg-frost px-1.5 text-[11.5px] font-medium text-accent-ink">Highlight</span>}
            {x.emphasis === 'leave_out' && <span className="absolute left-1 top-1 rounded-[4px] bg-black/70 px-1.5 text-[11.5px] text-white">Left out</span>}
            {x.state === 'answered' && !x.emphasis && <span className="absolute right-1 top-1 grid size-4 place-items-center rounded-full bg-white text-accent shadow-sm" title="You said something about this"><svg width="9" height="9" viewBox="0 0 16 16" aria-hidden><path d="M3.5 8.5l3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg></span>}
          </span>
          <span className={cx('mt-1.5 block truncate text-[12.5px]', sel === x.scene ? 'font-medium text-zinc-100' : 'text-zinc-200')}>{x.title}</span>
          <span className="block truncate text-[12px] text-zinc-400">{suggested === x.scene ? 'Suggested next' : [x.time, `${Math.round(x.seconds)} s filmed`].filter(Boolean).join(' · ')}</span>
        </button>
      ))}
    </div>
  )
}

/** Speaking as the first way in: real states from the real microphone, and words to check before anything is sent. */
function Voice({ locale, canHear, busy, onHeard }: {
  locale: string; canHear: boolean; busy: boolean; onHeard: (r: { text: string; audio: string }) => void
}) {
  const [mic, setMic] = useState<Mic>(canHear ? 'ready' : 'none')
  const [why, setWhy] = useState('')
  const [secs, setSecs] = useState(0)
  const bars = useRef<HTMLCanvasElement>(null)
  const live = useRef<{ stream: MediaStream; rec: MediaRecorder; ctx: AudioContext; chunks: Blob[]; raf: number; t0: number } | null>(null)
  const stopAll = () => {
    const l = live.current
    if (!l) return
    cancelAnimationFrame(l.raf)
    l.stream.getTracks().forEach((x) => x.stop())
    l.ctx.close().catch(() => {})
    live.current = null
  }
  useEffect(() => stopAll, [])

  const start = async () => {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') { setMic('blocked'); setWhy('This browser can’t record.'); return }
    setMic('asking')
    let stream: MediaStream
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }) }
    catch { setMic('blocked'); setWhy('The microphone is blocked for this page.'); return }
    const mimeType = MIME.find((x) => MediaRecorder.isTypeSupported(x))
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
    const ctx = new AudioContext()
    const an = ctx.createAnalyser()
    an.fftSize = 128
    ctx.createMediaStreamSource(stream).connect(an)
    const data = new Uint8Array(an.frequencyBinCount)
    const chunks: Blob[] = []
    rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data) }
    const t0 = performance.now()
    const draw = () => {
      an.getByteFrequencyData(data)                       // the level of her own voice, as it is
      const c = bars.current
      const g = c?.getContext('2d')
      if (c && g) {
        g.clearRect(0, 0, c.width, c.height)
        g.fillStyle = getComputedStyle(c).color
        const n = 28, w = c.width / n
        for (let i = 0; i < n; i++) {
          const h = Math.max(2, (data[Math.floor((i / n) * data.length * 0.7)] / 255) * c.height)
          g.fillRect(i * w + w * 0.25, (c.height - h) / 2, w * 0.5, h)
        }
      }
      setSecs((performance.now() - t0) / 1000)
      if (live.current) live.current.raf = requestAnimationFrame(draw)
    }
    live.current = { stream, rec, ctx, chunks, raf: 0, t0 }
    rec.start()
    setMic('listening')
    live.current.raf = requestAnimationFrame(draw)
  }

  const stop = async () => {
    const l = live.current
    if (!l) return
    const done = new Promise<Blob>((resolve) => { l.rec.onstop = () => resolve(new Blob(l.chunks, { type: l.rec.mimeType || 'audio/webm' })) })
    l.rec.stop()
    const held = (performance.now() - l.t0) / 1000
    const take = await done
    stopAll()
    if (held < 0.4) { setMic('ready'); return }
    setMic('processing')
    try {
      const r = await api.directorVoice(take, locale)
      onHeard(r)
      setMic('heard')
    } catch (e) { setMic('ready'); setWhy((e as Error).message) }
  }

  const label = { ready: 'Talk instead of typing', asking: 'Allow the microphone…', listening: `Listening · ${secs.toFixed(0)} s · click to stop`, processing: 'Hearing what you said…',
    heard: 'Heard. Click to say it again', blocked: `Microphone off. ${why}`, none: '' }[mic]
  // no recogniser on this computer: typing is the way, and no dead control is shown
  if (mic === 'none') return null
  const can = mic === 'ready' || mic === 'heard' || mic === 'listening'
  return (
    <div className="flex shrink-0 items-center gap-1.5">
      <canvas ref={bars} width={56} height={20} className={cx('h-5 w-14 text-accent', mic === 'listening' ? 'block' : 'hidden')} aria-hidden />
      <button type="button" disabled={busy || !can} aria-pressed={mic === 'listening'} onClick={() => (mic === 'listening' ? stop() : start())}
              title={label} aria-label={label}
              className={cx('grid size-8 place-items-center rounded-md transition-colors disabled:opacity-40',
                mic === 'listening' ? 'bg-rose-600 text-white' : mic === 'blocked' ? 'text-rose-300 hover:bg-raised' : 'text-zinc-400 hover:bg-raised hover:text-zinc-100')}>
        {mic === 'processing' ? <Spinner /> : (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></svg>
        )}
      </button>
      <span className="sr-only" role="status">{label}</span>
    </div>
  )
}

/** The story so far, as the scenes it is made of: what each is for, who said so, and what the first cut will look and sound like. */
function Proposal({ cut, d, setup, total, busy, fmt, look, music, vibe, style, onPicks, onPreview, onTalk, onWhole, run }: {
  cut?: ReactNode
  d: DirectorData; setup: SetupData | null; total: number; busy: boolean
  fmt: string; look: string; music: boolean; vibe: string | null; style: string | null
  onPicks: (p: Partial<Picks>) => void; onPreview: (scene: string) => void; onTalk: (scene: string) => void; onWhole: () => void
  run: (g: () => Promise<DirectorData>) => Promise<DirectorData | null>
}) {
  const dir = setup?.direction
  const lk = setup?.looks.find((l) => l.id === look)
  const last = d.moments[d.moments.length - 1]?.scene
  const guess = useMemo(() => d.opening.split(' What kind of story')[0].replace(/^I looked through your \d+ clips?\. /, ''), [d.opening])
  return (
    <div className="min-h-0 flex-1 overflow-y-auto px-5 pb-6">
      <div className="max-w-[980px]">
        <div className="flex items-baseline gap-3">
          <h2 className="font-display text-[34px] leading-tight text-zinc-100">{dir?.title ?? 'Your video'}</h2>
          <By by="vibecut" label="Working title, from when you filmed" />
        </div>
        <button type="button" onClick={onWhole} className="mt-2 block max-w-[70ch] text-left">
          {d.story ? <><span className="text-[15px] leading-snug text-zinc-100">“{d.story.text}”</span> <By by="you" label="In your words" /></>
            : <><span className="text-[15px] leading-snug text-zinc-300">{guess}</span> <By by="vibecut" label="A guess from the footage · tap to tell me the story" /></>}
        </button>

        {cut && (
          <div className="mt-5">
            <h3 className="text-[16px] font-semibold text-zinc-100">Your current cut</h3>
            <p className="mb-3 mt-0.5 text-[13px] text-zinc-300">Drag a scene to move it, rename it, or lock it so the next cut keeps it as it is.</p>
            <div className="overflow-hidden rounded-lg border border-line bg-panel">{cut}</div>
            <h3 className="mt-8 text-[16px] font-semibold text-zinc-100">For the next cut</h3>
            <p className="mt-0.5 text-[13px] text-zinc-300">What each scene is for when you press Make it again.</p>
          </div>
        )}
        <ol className={cx('grid gap-3 sm:grid-cols-2 xl:grid-cols-3', cut ? 'mt-3' : 'mt-5')}>
          {d.moments.map((x, i) => (
            <li key={x.scene} className={cx('overflow-hidden rounded-lg border border-line bg-panel', x.emphasis === 'leave_out' && 'opacity-60')}>
              <button type="button" onClick={() => onPreview(x.scene)} className="relative block w-full" title="Play this scene">
                <img src={x.thumb} alt="" className="aspect-video w-full bg-black object-cover" />
                <span className="absolute left-2 top-2 rounded bg-black/65 px-1.5 py-0.5 text-[12px] font-medium tabular-nums text-zinc-100">{i + 1}</span>
                <span className="absolute bottom-2 right-2 rounded bg-black/65 px-1.5 py-0.5 text-[12px] tabular-nums text-zinc-100">
                  {x.emphasis === 'leave_out' ? 'not in the video' : about(x.share * total)}
                </span>
              </button>
              <div className="space-y-2 px-3 pb-3 pt-2.5">
                <div className="flex items-baseline gap-2">
                  <span className="truncate text-[14px] font-medium text-zinc-100">{x.title}</span>
                  <span className="shrink-0 text-[12px] text-zinc-400">{x.time}</span>
                </div>
                <p className="text-[13px] leading-snug text-zinc-200">{x.purpose} <By by={x.by} /></p>
                {x.by === 'read' && x.fact && (
                  <p className="text-[12px] text-zinc-400">
                    Read from what you said.{' '}
                    <button type="button" className="underline hover:text-zinc-200" disabled={busy} onClick={() => run(() => api.directorScene(x.scene, { emphasis: x.emphasis ?? 'usual' }))}>That’s right</button>{' · '}
                    <button type="button" className="underline hover:text-zinc-200" disabled={busy} onClick={() => run(() => api.directorScene(x.scene, { emphasis: 'usual' }))}>No</button>
                  </p>
                )}
                <div className="flex flex-wrap gap-1" role="radiogroup" aria-label={`What ${x.title} is for`}>
                  {[...EMPH, ...(x.scene === last && d.moments.length > 1 ? [{ id: 'quiet' as const, label: 'Quiet ending' }] : [])].map((e) => {
                    const on = e.id === 'usual' ? !x.emphasis : x.emphasis === e.id
                    return (
                      <button key={e.id} type="button" role="radio" aria-checked={on} disabled={busy}
                              onClick={() => run(() => api.directorScene(x.scene, { emphasis: e.id }))}
                              className={cx('h-7 rounded-md border px-2.5 text-[13px] transition-colors', on ? 'border-accent/40 bg-selected text-accent' : 'border-line text-zinc-300 hover:bg-zinc-900')}>
                        {e.label}
                      </button>
                    )
                  })}
                </div>
                {x.emphasis !== 'leave_out' && <Line key={x.said} scene={x} busy={busy} run={run} />}
                {x.voice && <p className="text-[12px] text-zinc-300">Your own voice plays here.</p>}
                <button type="button" onClick={() => onTalk(x.scene)} className="text-[13px] font-medium text-accent hover:underline">Talk about this scene</button>
              </div>
            </li>
          ))}
        </ol>

        {setup && (
          <div className="mt-6 grid gap-x-8 gap-y-5 border-t border-line pt-5 md:grid-cols-2">
            <Row title="Frame">
              <Chips items={setup.formats.map((f) => ({ id: f.key, label: `${f.label.split(' ·')[0]} · ${about(f.seconds)}` }))} value={fmt} onPick={(v) => onPicks({ format: v })} />
            </Row>
            <Row title="Colour and look" note={lk?.line}>
              <div className="flex flex-wrap gap-1.5">
                {setup.looks.map((l) => (
                  <button key={l.id} type="button" aria-pressed={look === l.id} onClick={() => onPicks({ look: l.id })}
                          className={cx('flex h-8 items-center gap-2 rounded-md border pl-2 pr-3 text-[13px] transition-colors', look === l.id ? 'border-accent/40 bg-selected text-accent' : 'border-line text-zinc-300 hover:bg-zinc-900')}>
                    <span className="flex overflow-hidden rounded-sm">{l.palette.slice(0, 3).map((c) => <span key={c} className="size-3.5" style={{ background: c }} />)}</span>
                    {l.name}
                  </button>
                ))}
              </div>
            </Row>
            {(setup.styles?.length ?? 0) > 0 && (
              <Row title="In your style" note={setup.styles!.find((s) => s.id === style)?.line ?? 'Nothing of yours is laid over this one.'}>
                <Chips items={[{ id: '', label: 'As usual' }, ...setup.styles!.map((s) => ({ id: s.id, label: s.name }))]} value={style ?? ''} onPick={(v) => onPicks({ style: v || null })} />
              </Row>
            )}
            {(setup.vibes?.length ?? 0) > 0 && (
              <Row title="Cut it like" note={setup.vibes!.find((v) => v.id === vibe)?.line ?? 'Shot length and opening set by the frame.'}>
                <Chips items={[{ id: '', label: 'This frame’s own pace' }, ...setup.vibes!.map((v) => ({ id: v.id, label: v.name }))]} value={vibe ?? ''} onPick={(v) => onPicks({ vibe: v || null })} />
              </Row>
            )}
            <Row title="Music" note={music && dir ? `${dir.pace}, so music ${dir.music} (${dir.moods.join(', ')}), from your folder or free tracks.` : 'No music under this one.'}>
              <Chips items={[{ id: 'on', label: 'Music under it' }, { id: 'off', label: 'No music' }]} value={music ? 'on' : 'off'} onPick={(v) => onPicks({ music: v === 'on' })} />
            </Row>
            {dir && <Row title="Captions" note={dir.lines}><p className="text-[13px] text-zinc-200">{dir.captions}</p></Row>}
          </div>
        )}
        {d.will.length > 0 && (
          <div className="mt-6 border-t border-line pt-5">
            <h3 className="text-[16px] font-semibold text-zinc-100">What you said changes</h3>
            <ul className="mt-2 space-y-1 text-[13px] leading-snug text-zinc-200">{d.will.map((w) => <li key={w}>{w}</li>)}</ul>
            <button type="button" disabled={busy} onClick={() => run(() => api.directorForget())} className="mt-3 text-[12px] text-zinc-400 hover:text-rose-300">Forget everything I said</button>
          </div>
        )}
      </div>
    </div>
  )
}

/** Who said it: her, or only a suggestion read from the footage. */
function By({ by, label }: { by: 'you' | 'read' | 'vibecut'; label?: string }) {
  return (
    <span className={cx('ml-1.5 inline-flex items-center gap-1 whitespace-nowrap align-middle text-[12px]',
      by === 'you' ? 'font-medium text-accent' : 'text-zinc-400')}>
      <span aria-hidden className={cx('size-1.5 rounded-full', by === 'you' ? 'bg-accent' : 'bg-zinc-500')} />
      {label ?? (by === 'you' ? 'You said' : by === 'read' ? 'Read from your words' : 'Suggested')}
    </span>
  )
}

/** The line on screen at a scene: only ever her own words, typed here or said in the talk. */
function Line({ scene, busy, run }: { scene: DirectorMoment; busy: boolean; run: (g: () => Promise<DirectorData>) => Promise<DirectorData | null> }) {
  const [v, setV] = useState(scene.said)
  const save = () => { if (v.trim() !== scene.said) run(() => api.directorScene(scene.scene, { line: v })) }
  return (
    <div>
      <input value={v} maxLength={140} disabled={busy} placeholder="A line on screen here, in your words" aria-label={`Line on screen at ${scene.title}`}
             onChange={(e) => setV(e.target.value)} onBlur={save} onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur() }}
             className="w-full h-8 rounded-md border border-line bg-panel px-2.5 text-[13px] text-zinc-100 outline-none placeholder:text-zinc-500 focus:border-accent/60" />
      {scene.said && !scene.line && <p className="mt-1 text-[12px] text-zinc-300">Kept with the scene, not put on screen: it’s longer than a caption.</p>}
    </div>
  )
}

function Row({ title, note, children }: { title: string; note?: string | null; children: ReactNode }) {
  return (
    <div>
      <div className="mb-2 text-[14px] font-semibold text-zinc-100">{title}</div>
      {children}
      {note && <p className="mt-1.5 text-[13px] leading-snug text-zinc-300">{note}</p>}
    </div>
  )
}

function Chips({ items, value, onPick }: { items: { id: string; label: string }[]; value: string; onPick: (id: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((x) => (
        <button key={x.id} type="button" aria-pressed={value === x.id} onClick={() => onPick(x.id)} title={x.label}
                className={cx('h-8 max-w-[14rem] truncate rounded-md border px-3 text-[13px] transition-colors', value === x.id ? 'border-accent/40 bg-selected text-accent' : 'border-line text-zinc-300 hover:bg-zinc-900')}>
          {x.label}
        </button>
      ))}
    </div>
  )
}
