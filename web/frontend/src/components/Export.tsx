import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { bytes, dur } from '../format'
import { renderSchedule, safe, type Part, type UnderLayer } from '../overlayDraw'
import { drawGraphics, ensureGraphicFonts, graphicFrames, graphicsKey, pieceName } from '../graphicDraw'
import { ensureMotionPictures } from '../motionDraw'
import type { BoardStyle, ExportJob, ExportRecord, Graphic, Overlays, TimelineData } from '../types'
import { ago, Button } from '../ui'
import { SharePanel } from './SharePanel'
import { POST_ANSWERS } from '../firstRun'
import { track } from '../analytics'
import { ShipCheck } from './ShipCheck'

type Phase = { kind: 'ready' } | { kind: 'drawing'; done: number; of: number } | { kind: 'rendering'; job: ExportJob }
  | { kind: 'done'; job: ExportJob } | { kind: 'error'; message: string }

// Export: the edit, its words on screen and its music, as one file. The
// words are drawn here, by the same code as the preview, then composited
// by the server -- so the file shows exactly what the player showed.
// Past exports of this project are listed underneath (they're on the project).
export function Export({ tl, overlays, graphics = [], parts, music, credit, style, history = [], onClose, onFinished, answered = false }: {
  /** "would you actually post this?" was already answered after watching this cut */
  answered?: boolean
  tl: TimelineData
  overlays: Overlays
  /** the graphic animations, drawn under the captions by the same code as the preview */
  graphics?: Graphic[]
  parts: Part[]
  music: string | null
  credit?: string | null     // the track's licence line, copied with the caption
  style?: BoardStyle | null
  history?: ExportRecord[]
  onClose: () => void
  /** a video came out (App asks for the profile once it's closed) */
  onFinished?: () => void
}) {
  const [phase, setPhase] = useState<Phase>({ kind: 'ready' })
  const [withMusic, setWithMusic] = useState(!!music)
  const [withWords, setWithWords] = useState(overlays.items.length > 0)
  const [withArt, setWithArt] = useState(graphics.length > 0)
  // the file's name: the video's own until she types another
  const [name, setName] = useState('')
  const suggested = useRef('')
  useEffect(() => { api.exportName().then((r) => { suggested.current = r.name; setName((n) => n || r.name) }).catch(() => {}) }, [])
  const cancelled = useRef(false)
  const jobId = useRef<string | null>(null)
  const frame = tl.frame ?? { w: 1920, h: 1080 }
  const issues = overlays.findings.filter((f) => f.verdict === 'bad').length
  const busy = phase.kind === 'drawing' || phase.kind === 'rendering'

  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !busy) onClose() }
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [busy, onClose])

  // Versions made in this sitting before the one shown (the Share box's
  // "make a vertical version too" starts another from the same edit).
  const [made, setMade] = useState<ExportJob[]>([])
  // the export's place in the project's list, for "would you post this?"
  const base = useRef(history.length)

  // an export made again because the check found its file wrong (ShipCheck): which one it replaces
  const [again, setAgain] = useState<Record<string, string>>({})

  const go = async (other?: 'tall' | 'wide', redo?: string) => {
    cancelled.current = false
    if (phase.kind === 'done') setMade((m) => [...m, phase.job])
    try {
      const job = await api.exportCreate(withMusic, other, name.trim() !== suggested.current ? name.trim() : undefined)
      jobId.current = job.id
      let schedule: { frame: number | null; start: number; end: number }[] = []
      let moved = 0
      let boxes: Record<string, number[]> = {}
      const words = withWords ? overlays.items : []
      const art = withArt ? graphics.filter((g) => !g.off) : []
      if (words.length || art.length) {
        setPhase({ kind: 'drawing', done: 0, of: 1 })
        if (art.length) await Promise.all([ensureGraphicFonts(), ensureMotionPictures(art)])
        const under: UnderLayer | undefined = art.length ? {
          frames: graphicFrames(art, tl.fps, job.total),
          key: (t) => graphicsKey(art, t, tl.fps),
          draw: (ctx, t) => drawGraphics(ctx, job.size.w, job.size.h, art, t),
        } : undefined
        // a version in the other frame lays its captions out again: off the faces in it
        const faces = job.alt && words.length ? (await api.exportFaces(job.id).catch(() => ({ faces: [] }))).faces : []
        schedule = await renderSchedule({
          items: words, style: overlays.style, parts, fps: tl.fps, total: job.total, w: job.size.w, h: job.size.h, under,
          faces, onMoved: (n) => { moved = n }, onDrawn: (b) => { boxes = b },
          upload: async (n, png) => { await api.exportFrame(job.id, n, png) },
          onProgress: (done, of) => setPhase({ kind: 'drawing', done, of }),
          cancelled: () => cancelled.current,
        })
      }
      // what was drawn and where, so the finished file can be checked against it (ShipCheck)
      const m = safe(job.size.w, job.size.h)
      let s = await api.exportStart(job.id, schedule, moved, {
        drawn: [
          ...words.map((o) => ({ id: o.id, what: 'words' as const, kind: o.kind, text: [o.text, o.sub].filter(Boolean).join(' '),
            start: o.start, end: o.shown_end, box: boxes[o.id] ?? null, speech: !!o.heard, placed: !!o.place })),
          ...art.map((g) => ({ id: g.id, what: 'art' as const, kind: g.piece, name: pieceName(g), text: g.text ?? '', start: g.start, end: g.shown_end, box: null })),
        ],
        left: { words: withWords ? 0 : overlays.items.length, art: withArt ? 0 : graphics.length, music: !!music && !withMusic },
        safe: { l: m.l / job.size.w, r: m.r / job.size.w, t: m.t / job.size.h, b: m.b / job.size.h },
      })
      if (redo) setAgain((a) => ({ ...a, [job.id]: redo }))
      setPhase({ kind: 'rendering', job: s })
      while (s.stage !== 'done' && s.stage !== 'error' && s.stage !== 'cancelled') {
        await new Promise((r) => setTimeout(r, 400))
        s = await api.exportStatus(job.id)
        setPhase({ kind: 'rendering', job: s })
      }
      if (s.stage === 'done') { setPhase({ kind: 'done', job: s }); onFinished?.() }
      else if (s.stage === 'error') setPhase({ kind: 'error', message: s.error ?? 'The export failed.' })
      else setPhase({ kind: 'ready' })
    } catch (e) {
      if (cancelled.current) { setPhase({ kind: 'ready' }); return }
      setPhase({ kind: 'error', message: (e as Error).message })
    }
  }

  const cancel = async () => {
    cancelled.current = true
    if (jobId.current) await api.exportCancel(jobId.current).catch(() => {})
  }

  const [verdict, setVerdict] = useState<null | 'sending' | 'sent'>(null)
  const done = phase.kind === 'done'
  useEffect(() => { if (done && !answered) track('feedback_asked', { where: 'export' }) }, [done]) // eslint-disable-line react-hooks/exhaustive-deps
  const [note, setNote] = useState('')
  // The caption to paste: the title line, and the music credit its licence asks for
  const title = overlays.items.find((o) => o.kind === 'title')?.text ?? ''
  const caption = [title, credit && phase.kind === 'done' && phase.job.music ? `Music: ${credit}` : ''].filter(Boolean).join('\n')
  const pct = phase.kind === 'drawing' ? phase.done / Math.max(1, phase.of)
    : phase.kind === 'rendering' ? phase.job.progress : phase.kind === 'done' ? 1 : 0
  const drawing = [withWords && overlays.items.length && 'captions', withArt && graphics.length && 'animations'].filter(Boolean).join(' and ')
  const status = phase.kind === 'drawing' ? `Drawing the ${drawing}… ${phase.done}/${phase.of} frames`
    : phase.kind === 'rendering' ? ({
      waiting: 'Starting…', shots: `Rendering shots… ${phase.job.done} of ${phase.job.of}`, joining: 'Joining the shots…',
      finishing: `Adding ${phase.job.overlays ? 'words' : ''}${phase.job.overlays && phase.job.music ? ' and ' : ''}${phase.job.music ? 'music' : ''}${!phase.job.overlays && !phase.job.music ? 'sound' : ''}… ${Math.round(phase.job.progress * 100)}%`,
      done: 'Done', error: 'Failed', cancelled: 'Cancelled',
    } as const)[phase.job.stage] : ''

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/40" onPointerDown={(e) => { if (e.target === e.currentTarget && !busy) onClose() }}>
      <div role="dialog" aria-labelledby="export-title" className="max-h-[92vh] w-[520px] max-w-[92vw] overflow-y-auto rounded-xl border border-line bg-panel p-6 shadow-xl">
        <div className="flex items-baseline gap-2">
          <h2 id="export-title" className="text-[18px] font-semibold text-zinc-100">{phase.kind === 'done' ? 'Your video is ready' : 'Export'}</h2>
          <span className="text-[13px] tabular-nums text-muted">{dur(tl.total)} · {frame.h > frame.w ? 'vertical' : frame.h === frame.w ? 'square' : 'wide'}</span>
        </div>
        {phase.kind !== 'done' && <p className="mt-1.5 text-[13px] leading-snug text-zinc-300">
          One MP4 in <span className="text-zinc-300">Movies/VibeCut</span>. Your original clips are only read.
          {frame.h > frame.w ? ' Vertical, because most of this edit was filmed that way.' : ''}
        </p>}

        {phase.kind !== 'done' && <label className="mt-4 block text-[13px] text-zinc-300">
          File name
          <input value={name} onChange={(e) => setName(e.target.value)} disabled={busy} maxLength={80} aria-label="File name"
                 className="mt-1 block w-full rounded-md border border-line bg-zinc-900 px-3 py-2 text-[14px] text-zinc-100 focus:border-accent focus:outline-none" />
        </label>}

        {phase.kind !== 'done' && <div className="mt-5 space-y-2.5 text-[13px]">
          <Toggle on={withWords} disabled={!overlays.items.length || busy} onChange={setWithWords}
                  label={overlays.items.length ? `Captions (${overlays.items.length})` : 'Captions — none yet'} />
          {graphics.length > 0 && <Toggle on={withArt} disabled={busy} onChange={setWithArt} label={`Graphic animations (${graphics.length})`} />}
          <Toggle on={withMusic} disabled={!music || busy} onChange={setWithMusic}
                  label={music ? `Music: ${music}` : 'Music — none chosen under the edit'} />
          {style && (style.look || style.transitions || style.letterbox) && (
            <p className="rounded-md bg-zinc-900 px-3 py-2 text-[13px] leading-snug text-zinc-300">
              {style.ref ? `Borrowed from “${style.name}”` : `The ${style.name} look`}: {[style.look && 'its colour', style.transitions && (style.transitions.between !== 'cut' || style.transitions.open || style.transitions.close) && 'its transitions',
                style.letterbox && 'cinematic bars'].filter(Boolean).join(', ') || 'its timing'} — rendered here, not in the preview.
            </p>
          )}
          {withWords && issues > 0 && (
            <p className="rounded-md bg-amber-500/10 px-3 py-2 text-[13px] text-amber-200">
              {issues} caption{issues === 1 ? ' has' : 's have'} a problem a viewer would notice (cut off, too quick to read, or overlapping). They’re marked in Captions.
            </p>
          )}
        </div>}

        {phase.kind !== 'ready' && (
          <div className="mt-4">
            <div className="h-1 overflow-hidden rounded-full bg-zinc-800">
              <div className={`h-full rounded-full ${phase.kind === 'error' ? 'bg-rose-400' : 'bg-frost'} transition-[width] duration-300`} style={{ width: `${pct * 100}%` }} />
            </div>
            {status && <p className="mt-2 text-[13px] tabular-nums text-zinc-300">{status}</p>}
            {phase.kind === 'error' && <p className="mt-1.5 text-[12px] text-rose-300">{phase.message}</p>}
            {phase.kind === 'done' && (
              <p className="mt-2 text-[13px] text-zinc-200">Saved <span className="font-medium">{phase.job.file}</span>
                {phase.job.alt ? ` (${phase.job.size.h > phase.job.size.w ? 'vertical' : 'wide'} version)` : ''} in Movies/VibeCut.
                {phase.job.notes?.length ? <span className="block text-muted">{phase.job.notes.join(' ')}</span> : null}</p>
            )}
            {phase.kind === 'done' && overlays.items.some((o) => o.text?.trim()) && (
              <a href="/api/captions.srt" download className="mt-2 inline-flex w-fit items-center rounded-md border border-line px-3 py-2 text-[13px] text-zinc-100 transition-colors hover:bg-raised">
                Save the captions as a subtitle file (.srt)</a>
            )}
            {phase.kind === 'done' && made.length > 0 && (
              <ul className="mt-1.5 space-y-0.5 text-[12px] text-muted">
                {made.map((m) => (
                  <li key={m.id} className="flex gap-2"><span className="min-w-0 flex-1 truncate">Also made just now: {m.file}</span>
                    <a href={`/api/export/${m.id}/file`} download className="shrink-0 text-accent hover:underline">Download</a></li>
                ))}
              </ul>
            )}
            {phase.kind === 'done' && (
              <ShipCheck job={phase.job} after={again[phase.job.id]}
                         onAgain={() => go(phase.job.alt ? (phase.job.size.h > phase.job.size.w ? 'tall' : 'wide') : undefined, phase.job.id)} />
            )}
            {phase.kind === 'done' && <SharePanel job={phase.job} caption={caption} onOther={(f) => go(f)} />}
            {phase.kind === 'done' && !phase.job.alt && !answered && (
              // The one question that is the launch metric: would you actually post this? Asked here only when it
              // wasn't already answered after watching this cut (AfterMake.tsx asks the same three)
              <div className="mt-4 rounded-lg border border-line px-3 py-3">
                {verdict === 'sent' ? <p className="text-[13px] text-zinc-200">Thanks, noted.</p> : <>
                  <p className="text-[14px] font-semibold text-zinc-100">Would you actually post this?</p>
                  <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} aria-label="Why? (optional)" placeholder="Why? (optional)"
                         className="mt-2 h-8 w-full rounded-md border border-line bg-panel px-2.5 text-[13px] text-zinc-100 outline-none focus:border-accent" />
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {POST_ANSWERS.map(({ id: k, label }) => (
                      <button key={k} type="button" disabled={verdict === 'sending'}
                              onClick={async () => {
                                setVerdict('sending')
                                try { await api.exportVerdict(base.current + made.length, k, note); setVerdict('sent') }
                                catch { setVerdict(null) }
                              }}
                              className={`h-8 rounded-md px-3 text-[13px] ${k === 'yes' ? 'bg-frost font-medium text-accent-ink hover:bg-frost-hover' : 'border border-line text-zinc-200 hover:bg-zinc-900'}`}>{label}</button>
                    ))}
                  </div>
                </>}
              </div>
            )}
          </div>
        )}

        {history.length > 0 && phase.kind !== 'done' && (
          <div className="mt-5 border-t border-line pt-4">
            <div className="text-[14px] font-semibold text-zinc-100">Exported before</div>
            <ul className="mt-2 max-h-36 space-y-1.5 overflow-y-auto text-[13px]">
              {[...history].reverse().map((h, k) => (
                <li key={h.job} className="flex items-center gap-2">
                  <span className="min-w-0 flex-1 truncate text-zinc-300" title={h.path}>{h.file}</span>
                  <span className="shrink-0 text-[12px] tabular-nums text-muted">{dur(h.seconds)}{h.bytes ? ` · ${bytes(h.bytes)}` : ''} · {ago(h.at)}</span>
                  <a href={`/api/exports/${history.length - 1 - k}/file`} download className="shrink-0 text-[12px] text-accent hover:underline">Download</a>
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="mt-6 flex justify-end gap-2">
          {phase.kind === 'done' ? <>
            <Button variant="secondary" size="md" onClick={onClose}>Done</Button>
          </> : busy ? (
            <Button variant="secondary" size="md" onClick={cancel}>Cancel</Button>
          ) : <>
            <Button variant="ghost" size="md" onClick={onClose}>Close</Button>
            <Button variant="primary" size="md" onClick={() => go()} disabled={!tl.items.length}>
              {phase.kind === 'error' ? 'Try again' : 'Export video'}
            </Button>
          </>}
        </div>
      </div>
    </div>
  )
}

function Toggle({ on, disabled, onChange, label }: { on: boolean; disabled?: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <label className={`flex items-center gap-2 ${disabled ? 'text-zinc-600' : 'text-zinc-200'}`}>
      <input type="checkbox" className="size-4 accent-[#35638b]" checked={on && !disabled} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span className="truncate">{label}</span>
    </label>
  )
}
