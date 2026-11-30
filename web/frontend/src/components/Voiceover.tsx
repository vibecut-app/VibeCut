import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { Session } from '../types'
import { Button, cx, Dialog, Notice, Spinner } from '../ui'
import { dur } from '../format'

// Opt-in: the creator's own narration becomes the spine of the edit. A
// recording is heard on this Mac (nothing leaves it) and each line holds the
// screen for as long as it is said; a subtitle file or the script only
// estimates that. Lines nothing filmed shows stay empty on the timeline.

export type VoiceoverState = NonNullable<Session['voiceover']>

/** What holding the record button does to the player (App.tsx): play from
 *  the playhead with the edit's own sound low, and stop; the take lands. */
export type Recording = {
  locale: string
  /** starts playback; returns the second the take starts at */
  onStart: () => number
  onStop: () => void
  onDone: (s: Session) => void
}

const MIN_TAKE_S = 0.4
const MIME = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']

/** Press and hold to narrate over the picture (the user, 2026-10-26: "press
 *  hold and do a voice over"). Holding R does the same. Each hold is one take,
 *  sent as one file; the Mac hears it and the picture follows the lines. */
export function HoldToRecord({ record, canHear, compact, send, label = 'Hold to record', busyLabel, hotkey = true, refused }: {
  record: Recording; canHear: boolean; compact?: boolean
  /** Where the take goes instead of the voiceover (the Director's spoken answers): it is not put on the video. */
  send?: (take: Blob, at: number) => Promise<void>
  label?: string; busyLabel?: string
  /** holding R records too (not where there's a box to type in) */
  hotkey?: boolean
  /** what to say when the browser can't or won't record */
  refused?: string
}) {
  type Phase = 'idle' | 'asking' | 'recording' | 'sending'
  const [state, setState] = useState<Phase>('idle')
  const [level, setLevel] = useState(0)
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const live = useRef<{ stream: MediaStream; rec: MediaRecorder; ctx: AudioContext; chunks: Blob[]; at: number; t0: number; raf: number } | null>(null)
  // the phase as the event handlers see it, set before React renders it
  const phaseRef = useRef<Phase>('idle')
  const phase = (): string => phaseRef.current
  const set = (v: Phase) => { phaseRef.current = v; setState(v) }

  const begin = async () => {
    if (phase() !== 'idle') return
    setError(null)
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError(refused ? `This browser can’t record. ${refused}` : 'This browser can’t record. Drop a recording instead, or paste the words.')
      return
    }
    set('asking')
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      set('idle')
      setError(refused ? `The browser didn’t allow the microphone. ${refused}` : 'The browser didn’t allow the microphone. You can still drop a recording, or paste the words.')
      return
    }
    // the button may have been let go while the browser asked
    if (phase() !== 'asking') { stream.getTracks().forEach((t) => t.stop()); return }
    const mimeType = MIME.find((m) => MediaRecorder.isTypeSupported(m))
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
    const ctx = new AudioContext()
    const src = ctx.createMediaStreamSource(stream)
    const an = ctx.createAnalyser()
    an.fftSize = 512
    src.connect(an)
    const buf = new Float32Array(an.fftSize)
    const chunks: Blob[] = []
    rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data) }
    const at = record.onStart()
    const t0 = performance.now()
    const tick = () => {
      an.getFloatTimeDomainData(buf)
      let sum = 0
      for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i]
      setLevel(Math.min(1, Math.sqrt(sum / buf.length) * 4))
      setSeconds((performance.now() - t0) / 1000)
      if (live.current) live.current.raf = requestAnimationFrame(tick)
    }
    live.current = { stream, rec, ctx, chunks, at, t0, raf: 0 }
    rec.start()
    set('recording')
    live.current.raf = requestAnimationFrame(tick)
  }

  const finish = () => {
    if (phase() === 'asking') { set('idle'); return }
    const l = live.current
    if (!l || phase() !== 'recording') return
    live.current = null
    cancelAnimationFrame(l.raf)
    record.onStop()
    const held = (performance.now() - l.t0) / 1000
    const done = new Promise<Blob>((resolve) => {
      l.rec.onstop = () => resolve(new Blob(l.chunks, { type: l.rec.mimeType || 'audio/webm' }))
    })
    l.rec.stop()
    l.stream.getTracks().forEach((t) => t.stop())
    l.ctx.close().catch(() => {})
    setLevel(0)
    if (held < MIN_TAKE_S) { set('idle'); setError('Hold the button while you talk.'); return }
    set('sending')
    done.then(async (blob) => {
      try {
        if (send) await send(blob, l.at)
        else record.onDone(await api.voiceoverRecord(blob, l.at, record.locale))
      } catch (e) {
        setError((e as Error).message)
      } finally {
        set('idle')
        setSeconds(0)
      }
    })
  }

  // Holding R records too, release stops; taken before the timeline's own
  // keys so it never leaks into them. Not while typing in a box.
  useEffect(() => {
    if (!hotkey) return () => finish()
    const typing = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null
      return el?.tagName === 'INPUT' || el?.tagName === 'TEXTAREA' || !!el?.isContentEditable
    }
    const down = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() !== 'r' || e.metaKey || e.ctrlKey || e.altKey || typing(e)) return
      e.preventDefault()
      e.stopImmediatePropagation()
      if (!e.repeat) void begin()
    }
    const up = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() !== 'r' || typing(e)) return
      e.preventDefault()
      e.stopImmediatePropagation()
      finish()
    }
    const blur = () => finish()
    window.addEventListener('keydown', down, true)
    window.addEventListener('keyup', up, true)
    window.addEventListener('blur', blur)
    return () => {
      window.removeEventListener('keydown', down, true)
      window.removeEventListener('keyup', up, true)
      window.removeEventListener('blur', blur)
      finish()
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const on = state === 'recording'
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-3">
        <button type="button" disabled={state === 'sending'}
                aria-pressed={on} aria-label={send ? label : 'Hold to record a voiceover over the picture'}
                onPointerDown={(e) => { if (e.button !== 0) return; e.currentTarget.setPointerCapture(e.pointerId); void begin() }}
                onPointerUp={finish} onPointerCancel={finish} onLostPointerCapture={finish}
                onContextMenu={(e) => e.preventDefault()}
                className={cx('flex select-none items-center gap-2 rounded-full border px-4 py-2 font-serif text-[15px] transition-colors',
                  on ? 'border-rose-400 bg-rose-500/15 text-rose-100' : state === 'sending' ? 'border-line text-zinc-400'
                    : 'border-line text-zinc-100 hover:border-zinc-500 active:bg-raised')}>
          <span className={cx('inline-block size-3 rounded-full', on ? 'animate-pulse bg-rose-400' : 'bg-rose-500/70')} aria-hidden />
          {state === 'sending' ? <><Spinner className="size-4" /> {busyLabel ?? (canHear ? 'Listening to your take…' : 'Placing your take…')}</>
            : on ? `Recording · ${seconds.toFixed(1)} s` : state === 'asking' ? 'Asking for the microphone…' : label}
        </button>
        {/* the level meter: the mic is live when it moves */}
        <div className="h-2 w-24 overflow-hidden rounded-full bg-zinc-800" aria-hidden>
          <div className={cx('h-full rounded-full transition-[width] duration-75', level > 0.85 ? 'bg-amber-400' : 'bg-emerald-400')}
               style={{ width: `${Math.round(level * 100)}%` }} />
        </div>
        {!compact && hotkey && <span className="text-[12px] text-zinc-500">or hold R</span>}
      </div>
      {!compact && (
        <p className="font-serif text-[15px] leading-snug text-zinc-300">
          Press and hold: the picture plays from the playhead with its sound low while you talk. Let go to stop.
          {canHear ? ' Each hold is one take; a take over an earlier one replaces that stretch.' : ' Hearing what you said needs macOS 26, so here the take goes under the picture as it is.'}
        </p>
      )}
      {error && <p className="text-[12px] text-amber-200">{error}</p>}
    </div>
  )
}

const LANGS: { id: string; label: string }[] = [{ id: 'en-US', label: 'English' }, { id: 'zh-CN', label: '中文' }]
const RECORDING = /\.(m4a|mp3|wav|aiff?|caf|aac|ogg|flac|opus|webm|mp4|mov)$/i

export function VoiceoverDialog({ canHear, current, locale: locale0, record, onDone, onClose }: {
  /** this Mac can transcribe (capabilities.speech); elsewhere a recording can't be heard */
  canHear: boolean
  current: VoiceoverState | null
  locale: string
  record: Recording
  onDone: (s: Session) => void
  onClose: () => void
}) {
  const [file, setFile] = useState<File | null>(null)
  const [locale, setLocale] = useState(locale0)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [over, setOver] = useState(false)
  const pick = useRef<HTMLInputElement>(null)
  const pickWords = useRef<HTMLInputElement>(null)

  const take = (f: File | undefined) => {
    if (!f) return
    setError(null)
    if (RECORDING.test(f.name)) { setFile(f); return }
    // a subtitle file or a script goes in the words box
    f.text().then((t) => { setText(t); setFile(null) }).catch(() => setError(`Couldn’t read ${f.name}`))
  }

  const go = async () => {
    if (busy) return
    setError(null)
    try {
      let s: Session
      if (file) {
        setBusy('Reading the recording…')
        const up = await api.voiceoverUpload(file)
        setBusy('Listening to your recording on this Mac…')
        s = await api.voiceover({ path: up.path, locale })
      } else {
        setBusy('Following your lines…')
        s = await api.voiceover({ text })
      }
      onDone(s)
      onClose()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(null)
    }
  }

  const ready = !!file || !!text.trim()
  return (
    <Dialog title={current ? 'Change the voiceover' : 'Add a voiceover'} width={560} busy={!!busy} onClose={onClose}
            sub="Your narration sets the time: each line holds the screen for as long as you say it. Lines nothing you filmed shows stay empty on the timeline — drag a clip from Media onto each."
            footer={<>
              <Button onClick={onClose} disabled={!!busy}>Cancel</Button>
              <Button variant="primary" onClick={go} disabled={!ready || !!busy}>
                {busy ? <><Spinner className="size-4" /> {busy}</> : 'Follow it'}
              </Button>
            </>}>
      <div className="space-y-4">
        <section className="space-y-2">
          <h3 className="font-serif text-[17px] text-zinc-100">Say it over the picture</h3>
          <HoldToRecord record={{ ...record, onDone: (s) => { record.onDone(s); onClose() } }} canHear={canHear} />
        </section>

        <section className="space-y-2">
          <h3 className="font-serif text-[17px] text-zinc-100">Or a recording you made</h3>
          {canHear ? (
            <>
              <div role="button" tabIndex={0}
                   onClick={() => pick.current?.click()}
                   onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') pick.current?.click() }}
                   onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); setOver(true) }}
                   onDragLeave={() => setOver(false)}
                   onDrop={(e) => { e.preventDefault(); e.stopPropagation(); setOver(false); take(e.dataTransfer.files?.[0]) }}
                   className={cx('grid cursor-pointer place-items-center rounded-xl border border-dashed px-4 py-5 text-center',
                     over ? 'border-accent bg-accent/10' : 'border-zinc-700 hover:border-zinc-500')}>
                {file ? (
                  <span className="font-serif text-[16px] text-zinc-100">{file.name} <span className="text-[13px] text-zinc-400">· {(file.size / 1e6).toFixed(1)} MB</span></span>
                ) : (
                  <span className="font-serif text-[16px] leading-snug text-zinc-300">
                    Drop the recording here, or click to choose it<br />
                    <span className="text-[13px] text-zinc-500">Voice Memos, your phone, a video of you talking — any sound file</span>
                  </span>
                )}
              </div>
              <input ref={pick} type="file" className="hidden" accept="audio/*,video/*,.m4a,.mp3,.wav,.aiff,.caf,.mp4,.mov"
                     onChange={(e) => { take(e.target.files?.[0]); e.target.value = '' }} />
              <div className="flex items-center gap-2">
                <span className="font-serif text-[15px] text-zinc-300">Spoken in</span>
                {LANGS.map((l) => (
                  <button key={l.id} type="button" aria-pressed={locale === l.id} onClick={() => setLocale(l.id)}
                          className={cx('rounded-full border px-3 py-1 text-[12px]',
                            locale === l.id ? 'border-accent bg-accent text-accent-ink' : 'border-line text-zinc-300 hover:border-zinc-500')}>
                    {l.label}
                  </button>
                ))}
                <span className="ml-auto text-[12px] text-zinc-500">Heard on this Mac. Nothing is sent anywhere.</span>
              </div>
            </>
          ) : (
            <Notice tone="warn">Hearing a recording needs macOS 26 with the Xcode command-line tools. On this computer, bring the subtitles (.srt) or the script instead.</Notice>
          )}
        </section>

        <section className="space-y-2">
          <h3 className="font-serif text-[17px] text-zinc-100">Or the words</h3>
          <textarea rows={5} value={text} onChange={(e) => { setText(e.target.value); if (e.target.value.trim()) setFile(null) }} disabled={!!busy}
                    placeholder={'1\n00:00:00,000 --> 00:00:03,500\nWe started the morning at the market.\n\n— or just the script —'}
                    className="block w-full resize-y rounded-lg border border-line bg-ink px-3 py-2 font-mono text-[12px] text-zinc-100 outline-none placeholder:text-zinc-600 focus:border-zinc-500" />
          <div className="flex items-center gap-2">
            <Button size="sm" onClick={() => pickWords.current?.click()} disabled={!!busy}>Open a subtitle file</Button>
            <input ref={pickWords} type="file" className="hidden" accept=".srt,.vtt,.txt,text/plain"
                   onChange={(e) => { take(e.target.files?.[0]); e.target.value = '' }} />
            <span className="text-[12px] text-zinc-500">Subtitles are timed as the file says; a script’s timing is guessed from its words.</span>
          </div>
        </section>

        {error && <Notice tone="bad">{error}</Notice>}
        {current && (
          <p className="text-[12px] text-zinc-500">
            Now following {current.lines} lines, {dur(current.total)}{current.name ? ` (${current.name})` : ''}. A new one replaces it; Undo brings this one back.
          </p>
        )}
      </div>
    </Dialog>
  )
}

/** The Audio tab with nothing clicked: what the edit follows, and the way in. */
export function VoiceoverRow({ current, canHear, record, onOpen }: {
  current: VoiceoverState | null; canHear: boolean; record: Recording; onOpen: () => void
}) {
  if (!current || !current.following) {
    return (
      <div className="space-y-3">
        <HoldToRecord record={record} canHear={canHear} />
        {current?.takes ? (
          <p className="font-serif text-[15px] leading-snug text-amber-200">
            {current.takes} take{current.takes === 1 ? '' : 's'} under the picture, nothing heard in {current.unheard === current.takes ? (current.takes === 1 ? 'it' : 'them') : `${current.unheard} of them`}.
            Type the lines under Add a voiceover… and the picture will follow them.
          </p>
        ) : (
          <p className="font-serif text-[15px] leading-snug text-zinc-300">
            Or bring a recording you made, or the words. The picture is cut to your voice, line by line.
          </p>
        )}
        <Button onClick={onOpen}>Add a voiceover…</Button>
      </div>
    )
  }
  const how = current.recorded ? `recorded over the picture in ${current.takes} take${current.takes === 1 ? '' : 's'}`
    : { measured: 'timed from your recording', estimated: 'timed from your subtitles', text_only: 'timed from the words' }[current.timing]
  return (
    <div className="space-y-2">
      <HoldToRecord record={record} canHear={canHear} compact />
      <p className="font-serif text-[16px] leading-snug text-zinc-100">
        {current.lines} line{current.lines === 1 ? '' : 's'}, {dur(current.total)} — {how}.
      </p>
      {current.unheard > 0 && (
        <p className="font-serif text-[15px] leading-snug text-amber-200">
          Nothing could be heard in {current.unheard} take{current.unheard === 1 ? '' : 's'}; {current.unheard === 1 ? 'it plays' : 'they play'} under the picture as recorded.
        </p>
      )}
      {current.empty_now > 0 ? (
        <p className="font-serif text-[15px] leading-snug text-amber-200">
          {current.empty_now} empty space{current.empty_now === 1 ? '' : 's'} on the timeline: nothing you filmed shows what those lines say. Drag a clip from Media onto each.
        </p>
      ) : current.gaps.length > 0 ? (
        <p className="font-serif text-[15px] leading-snug text-zinc-300">Every empty space is filled.</p>
      ) : null}
      {current.gaps.length > 0 && (
        <ul className="space-y-1 text-[12px] text-zinc-400">
          {current.gaps.map((g) => (
            <li key={`${g.line}-${g.at}`}><span className="text-zinc-300">“{g.text}”</span> — {g.reason}</li>
          ))}
        </ul>
      )}
      {current.strip && <p className="text-[12px] text-zinc-500">Your voice is on its own strip under the picture; the music sits under it.</p>}
      <Button size="sm" onClick={onOpen}>Change the voiceover…</Button>
    </div>
  )
}
