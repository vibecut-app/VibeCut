import { useEffect, useRef, useState } from 'react'
import { api, type DirectorAsk, type DirectorData, type DirectorFact } from '../api'
import { Button, cx, Dialog, inputCls, Notice } from '../ui'
import { HoldToRecord } from './Voiceover'

// The Director (backend director.py): a talk about the footage before it is
// cut. The picture says what was filmed, never what it meant, so a few
// moments are shown and asked about, each skippable, and what she says
// changes the cut: the highlight opens it, a scene she names is left out,
// a short line goes on screen as typed. Her spoken answers stay private
// unless she ticks one to be heard in the video.

type Step = 'open' | 'tell' | 'talk' | 'heard'

const TAG: Record<string, string> = { highlight: 'the highlight', leave_out: 'left out', quiet: 'a quiet ending', say: 'you’ll say something' }
const tagsOf = (f: DirectorFact) => [
  f.means.leave_out ? TAG.leave_out : null, f.means.highlight && !f.means.leave_out ? TAG.highlight : null,
  f.means.ending ? TAG[f.means.ending] : null,
].filter(Boolean) as string[]

export function Director({ locale, onDone, onClose, note }: {
  locale: string
  /** on to the frame and the look; the talk is kept either way */
  onDone: () => void
  onClose: () => void
  note: (m: string) => void
}) {
  const [d, setD] = useState<DirectorData | null>(null)
  const [step, setStep] = useState<Step>('open')
  const [at, setAt] = useState(0)                 // which question
  const [text, setText] = useState('')
  const [chip, setChip] = useState<string | null>(null)
  const [audio, setAudio] = useState<string | null>(null)   // a recording just heard, waiting to be confirmed
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const video = useRef<HTMLVideoElement>(null)
  const box = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    api.director().then((r) => {
      setD(r)
      if (r.facts.length || r.story) setStep('heard')
    }, (e) => { note((e as Error).message); onClose() })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const ask: DirectorAsk | undefined = d?.asks[at]

  // a question opens with what she answered before, so going back shows it
  useEffect(() => {
    if (step !== 'talk' || !d || !ask) return
    const f = d.facts.find((x) => x.id === ask.fact)
    setText(f?.text ?? '')
    setChip(f?.chip ?? null)
    setAudio(null)
    setError(null)
  }, [step, at, ask?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const run = async (f: () => Promise<DirectorData>): Promise<DirectorData | null> => {
    setBusy(true)
    setError(null)
    try { const r = await f(); setD(r); return r } catch (e) { setError((e as Error).message); return null } finally { setBusy(false) }
  }

  const finish = async () => {
    await run(() => api.directorMode({ done: true }))
    onDone()
  }

  const next = async () => {
    if (!d || !ask) return
    const said = text.trim()
    const before = d.facts.find((x) => x.id === ask.fact)
    const same = before && before.text === said && (before.chip ?? null) === chip && !audio
    if (!same) {
      const r = said || chip ? await run(() => api.directorAnswer({ ask: ask.id, text: said, chip, audio }))
        : await run(() => api.directorSkip(ask.id))
      if (!r) return
    }
    if (at + 1 < d.asks.length) setAt(at + 1)
    else setStep('heard')
  }

  const skip = async () => {
    if (!d || !ask) return
    if (!(await run(() => api.directorSkip(ask.id)))) return
    if (at + 1 < d.asks.length) setAt(at + 1)
    else setStep('heard')
  }

  const talk = (blob: Blob) => api.directorVoice(blob, locale).then((r) => { setText(r.text); setAudio(r.audio); setError(null) })

  const mic = d && (d.can_hear ? (
    <HoldToRecord compact hotkey={false} canHear label="Hold to talk" busyLabel="Listening…" refused="Type your answer instead."
                  record={{ locale, onStart: () => { video.current?.pause(); return 0 }, onStop: () => { video.current?.play().catch(() => {}) }, onDone: () => {} }}
                  send={talk} />
  ) : (
    <p className="text-[12px] text-muted">Speaking your answers needs macOS 26 on this computer. Type them here.</p>
  ))

  if (!d) {
    return <Dialog title="Before I cut it" sub="Looking through your clips…" onClose={onClose} width={720}><div className="h-40" /></Dialog>
  }

  if (step === 'open') {
    return (
      <Dialog title="Before I cut it" onClose={onClose} width={720}>
        <p className="font-serif text-[18px] leading-snug text-zinc-100">{d.opening}</p>
        <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
          {d.scenes.map((s) => (
            <figure key={s.id} className="w-[104px] shrink-0">
              <img src={s.thumb} alt="" className="aspect-video w-full rounded-lg bg-black object-cover" />
              <figcaption className="mt-1 truncate text-[11px] text-zinc-300" title={s.title}>{s.title}</figcaption>
              <div className="truncate text-[10px] text-muted">{[s.time, s.place].filter(Boolean).join(' · ') || `${s.clips} clip${s.clips === 1 ? '' : 's'}`}</div>
            </figure>
          ))}
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-3">
          {([
            ['talk', 'Let’s talk it through', d.asks.length ? `I’ll show you ${d.asks.length} moment${d.asks.length === 1 ? '' : 's'} and ask about each. Skip any.` : 'Nothing here needs asking about.', !d.asks.length],
            ['tell', 'I’ll tell you the story', 'In your own words, typed or spoken. A sentence is plenty.', false],
            ['surprise', 'Surprise me', 'No questions. I cut it from what I can see.', false],
          ] as [Step | 'surprise', string, string, boolean][]).map(([k, title, line, off]) => (
            <button key={k} type="button" disabled={off || busy}
                    onClick={async () => {
                      if (k === 'surprise') { await run(() => api.directorMode({ mode: 'surprise', done: true })); onDone(); return }
                      await run(() => api.directorMode({ mode: k as 'talk' | 'tell' }))
                      if (k === 'tell') setText(d.story?.text ?? '')
                      setAt(0)
                      setStep(k as Step)
                    }}
                    className={cx('rounded-xl border px-3 py-3 text-left disabled:opacity-40',
                      k === 'talk' ? 'border-accent bg-raised' : 'border-line hover:border-zinc-500')}>
              <div className="font-serif text-[16px] text-zinc-100">{title}</div>
              <div className="mt-1 text-[12px] leading-snug text-zinc-400">{line}</div>
            </button>
          ))}
        </div>
        <p className="mt-3 text-[11px] text-muted">
          Nothing you say here leaves this computer{d.ai ? ' unless AI plans the edit, and then only as text' : ''}. A spoken answer is never in the video unless you tick it.
        </p>
        {error && <p className="mt-2 text-[12px] text-rose-300">{error}</p>}
      </Dialog>
    )
  }

  if (step === 'tell') {
    return (
      <Dialog title="Tell me the story" sub="Talk like you’d tell a friend what happened. It doesn’t have to be tidy." onClose={onClose} width={640}
              footer={<>
                <Button variant="ghost" onClick={() => setStep(d.facts.length || d.story ? 'heard' : 'open')} disabled={busy}>Back</Button>
                <Button variant="primary" disabled={busy}
                        onClick={async () => { if (await run(() => api.directorAnswer({ ask: null, text: text.trim(), audio }))) { setAudio(null); setStep('heard') } }}>
                  {text.trim() ? 'That’s the story' : 'Nothing to add'}
                </Button>
              </>}>
        <textarea ref={box} autoFocus value={text} onChange={(e) => { setText(e.target.value); if (!e.target.value.trim()) setAudio(null) }} rows={5}
                  placeholder="Honestly today was kind of chaotic. I woke up late, rushed to class, and then…"
                  className={cx(inputCls, 'resize-none font-serif text-[15px] leading-snug')} />
        <div className="mt-3">{mic}</div>
        {audio && <p className="mt-2 text-[12px] text-zinc-300">That’s what I heard. Fix anything that’s wrong, then go on.</p>}
        {error && <p className="mt-2 text-[12px] text-amber-200">{error}</p>}
      </Dialog>
    )
  }

  if (step === 'talk' && ask) {
    return (
      <Dialog title={<>{ask.title}{ask.time ? <span className="text-zinc-400"> · {ask.time}</span> : null}</>}
              sub={`Moment ${at + 1} of ${d.asks.length}${ask.place ? ` · ${ask.place}` : ''} · Why I’m asking: ${ask.why}.`}
              onClose={onClose} width={760}
              footer={<>
                <Button variant="ghost" className="mr-auto" onClick={skip} disabled={busy}>Skip this one</Button>
                <Button variant="ghost" disabled={busy} onClick={() => (at > 0 ? setAt(at - 1) : setStep('open'))}>Back</Button>
                <Button variant="primary" onClick={next} disabled={busy}>{at + 1 < d.asks.length ? 'Next' : 'Done'}</Button>
              </>}>
        <div className="grid gap-4 sm:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <Moment key={ask.id} ask={ask} video={video} />
          <div className="min-w-0">
            <p className="font-serif text-[19px] leading-snug text-zinc-100">{ask.question}</p>
            <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Suggested answers">
              {ask.chips.map((c) => (
                <button key={c.id} type="button" aria-pressed={chip === c.id}
                        onClick={() => { setChip(chip === c.id ? null : c.id); if (c.id === 'say') box.current?.focus() }}
                        className={cx('rounded-full border px-3 py-1 text-[13px]',
                          chip === c.id ? 'border-accent bg-raised text-zinc-100' : 'border-line text-zinc-300 hover:text-zinc-100')}>
                  {c.label}
                </button>
              ))}
            </div>
            <textarea ref={box} value={text} onChange={(e) => { setText(e.target.value); if (!e.target.value.trim()) setAudio(null) }} rows={3}
                      placeholder={`In your words, if you like. ${ask.hints[0] ?? ''}`}
                      className={cx(inputCls, 'mt-3 resize-none font-serif text-[15px] leading-snug')} />
            <div className="mt-2">{mic}</div>
            {audio && <p className="mt-2 text-[12px] text-zinc-300">That’s what I heard. Fix anything that’s wrong, then go on.</p>}
            {!text.trim() && ask.hints.length > 1 && <p className="mt-2 text-[12px] text-muted">Not sure what to say? {ask.hints[1]} Or skip it.</p>}
            {error && <p className="mt-2 text-[12px] text-amber-200">{error}</p>}
          </div>
        </div>
      </Dialog>
    )
  }

  // what was heard, and what it changes
  const open = d.asks.filter((a) => a.state === 'open').length
  return (
    <Dialog title="Here’s what I heard" sub="Yours to change. Nothing here is used until you make the video."
            onClose={onClose} width={680}
            footer={<>
              {(d.facts.length > 0 || d.story) && (
                <Button variant="ghost" className="mr-auto" disabled={busy}
                        onClick={async () => { if (await run(() => api.directorForget())) setStep('open') }}>Forget all of it</Button>
              )}
              <Button variant="ghost" disabled={busy} onClick={() => { setText(d.story?.text ?? ''); setAudio(null); setStep('tell') }}>{d.story ? 'Change the story' : 'Tell the story'}</Button>
              {d.asks.length > 0 && (
                <Button variant="ghost" disabled={busy} onClick={() => { setAt(Math.max(0, d.asks.findIndex((a) => a.state === 'open'))); setStep('talk') }}>
                  {open ? `${open} more moment${open === 1 ? '' : 's'}` : 'Go through them again'}
                </Button>
              )}
              <Button variant="primary" onClick={finish} disabled={busy}>{d.made ? 'Make it again with this' : 'Pick the frame and look'}</Button>
            </>}>
        {!d.facts.length && !d.story && <p className="font-serif text-[16px] text-zinc-300">Nothing yet. That’s fine: I’ll cut it from what I can see.</p>}
        {d.story && (
          <div className="rounded-xl border border-line px-3 py-2.5">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">The story, in your words</div>
            <p className="mt-1 font-serif text-[16px] leading-snug text-zinc-100">“{d.story.text}”</p>
          </div>
        )}
        <ul className="mt-2 space-y-2">
          {d.facts.map((f) => (
            <li key={f.id} className="rounded-xl border border-line px-3 py-2.5">
              <div className="flex items-baseline gap-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">{f.title}{f.time ? ` · ${f.time}` : ''}</span>
                {tagsOf(f).map((t) => <span key={t} className="rounded-full bg-accent/20 px-2 py-px text-[11px] text-zinc-100">{t}</span>)}
                <button type="button" aria-label={`Forget what you said about ${f.title}`} disabled={busy}
                        onClick={() => run(() => api.directorDrop(f.id))}
                        className="ml-auto text-[12px] text-muted hover:text-rose-300">Forget</button>
              </div>
              {f.text ? <p className="mt-1 font-serif text-[16px] leading-snug text-zinc-100">“{f.text}”</p>
                : <p className="mt-1 font-serif text-[15px] text-zinc-300">You tapped an answer; no words.</p>}
              {f.read === 'rules' && tagsOf(f).length > 0 && (
                <p className="mt-1 text-[12px] text-zinc-400">
                  I took that as {tagsOf(f).join(' and ')}.{' '}
                  <button type="button" className="underline hover:text-zinc-200" disabled={busy}
                          onClick={() => run(() => api.directorFact(f.id, { means: {} }))}>Not what I meant</button>
                </p>
              )}
              {f.voice && (
                <label className="mt-2 flex items-start gap-2 text-[12px] leading-snug text-zinc-300">
                  <input type="checkbox" className="mt-0.5" checked={f.voice.use} disabled={busy || !!f.means.leave_out}
                         onChange={(e) => run(() => api.directorFact(f.id, { use_voice: e.target.checked }))} />
                  <span>Play my own voice saying this in the video ({f.voice.seconds.toFixed(1)} s).{' '}
                    <span className="text-muted">Unticked, the recording stays on this computer and is never in the video.</span></span>
                </label>
              )}
            </li>
          ))}
        </ul>
        {d.will.length > 0 && (
          <Notice className="mt-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider">What this changes</div>
            <ul className="mt-1 list-disc space-y-0.5 pl-4 font-serif text-[14px] leading-snug">
              {d.will.map((w) => <li key={w}>{w}</li>)}
            </ul>
          </Notice>
        )}
        {error && <p className="mt-2 text-[12px] text-rose-300">{error}</p>}
    </Dialog>
  )
}

// The seconds a question is about, playing in a loop. Muted until asked:
// a browser won't start sound by itself, and the question is the point.
function Moment({ ask, video }: { ask: DirectorAsk; video: React.RefObject<HTMLVideoElement | null> }) {
  const [sound, setSound] = useState(false)
  const seek = () => {
    const v = video.current
    if (!v) return
    v.currentTime = ask.t0
    v.play().catch(() => {})
  }
  return (
    <div className="min-w-0">
      <div className="relative overflow-hidden rounded-xl bg-black">
        <video ref={video} src={ask.video} poster={ask.thumb} muted={!sound} playsInline preload="auto"
               onLoadedMetadata={seek}
               onTimeUpdate={(e) => { const v = e.currentTarget; if (v.currentTime >= ask.t1 || v.currentTime < ask.t0 - 0.3) v.currentTime = ask.t0 }}
               onEnded={seek}
               className="aspect-video w-full object-contain" />
        <button type="button" aria-pressed={sound} onClick={() => setSound(!sound)}
                className="absolute bottom-2 right-2 rounded-full bg-black/60 px-2.5 py-1 text-[11px] text-zinc-100 hover:bg-black/80">
          {sound ? 'Sound on' : 'Sound off'}
        </button>
      </div>
      <p className="mt-1 text-[11px] text-muted">{(ask.t1 - ask.t0).toFixed(0)} seconds of what you filmed here, on a loop.</p>
    </div>
  )
}
