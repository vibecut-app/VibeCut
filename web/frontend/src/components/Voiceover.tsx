import { useRef, useState } from 'react'
import { api } from '../api'
import type { Session } from '../types'
import { Button, cx, Dialog, Notice, Spinner } from '../ui'
import { dur } from '../format'

// Opt-in: the creator's own narration becomes the spine of the edit. A
// recording is heard on this Mac (nothing leaves it) and each line holds the
// screen for as long as it is said; a subtitle file or the script only
// estimates that. Lines nothing filmed shows stay empty on the timeline.

export type VoiceoverState = NonNullable<Session['voiceover']>

const LANGS: { id: string; label: string }[] = [{ id: 'en-US', label: 'English' }, { id: 'zh-CN', label: '中文' }]
const RECORDING = /\.(m4a|mp3|wav|aiff?|caf|aac|ogg|flac|opus|webm|mp4|mov)$/i

export function VoiceoverDialog({ canHear, current, locale: locale0, onDone, onClose }: {
  /** this Mac can transcribe (capabilities.speech); elsewhere a recording can't be heard */
  canHear: boolean
  current: VoiceoverState | null
  locale: string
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
          <h3 className="font-serif text-[17px] text-zinc-100">Your recording</h3>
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
          <h3 className="font-serif text-[17px] text-zinc-100">{canHear ? 'Or the words' : 'The words'}</h3>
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
export function VoiceoverRow({ current, onOpen }: { current: VoiceoverState | null; onOpen: () => void }) {
  if (!current || !current.following) {
    return (
      <div className="space-y-2">
        <p className="font-serif text-[15px] leading-snug text-zinc-300">
          Recorded what you want to say over it? The picture is cut to your voice, line by line.
        </p>
        <Button onClick={onOpen}>Add a voiceover…</Button>
      </div>
    )
  }
  const how = { measured: 'timed from your recording', estimated: 'timed from your subtitles', text_only: 'timed from the words' }[current.timing]
  return (
    <div className="space-y-2">
      <p className="font-serif text-[16px] leading-snug text-zinc-100">
        {current.lines} line{current.lines === 1 ? '' : 's'}, {dur(current.total)} — {how}.
      </p>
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
