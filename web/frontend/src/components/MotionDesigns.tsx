import { useEffect, useRef, useState } from 'react'
import { drawGraphics, ensureGraphicFonts } from '../graphicDraw'
import { sampleMotion, settledAt, warmPictures } from '../motionDraw'
import { useLoop } from '../styleNames'
import type { Graphic, MotionCatalogue, MotionDesign, MotionSuggest } from '../types'
import { cx } from '../ui'
import { Icon } from './icons'
import { Chip, SaveChip, Slider } from './Inspector'
import { Tile } from './StyleBars'

// Motion designs (backend motion.py): editorial graphics drawn over her own
// frames. The director's few moments first ("where a design fits", free,
// with the AI's choice priced beside it when AI is on), then the designs by
// what they are for, each tile playing its own sample. A picked design shows
// its parameters, a box for a change in plain words, and its own switch, so
// one can be turned off or removed without touching the others.

const TILE_W = 112, TILE_H = 76
const GRID = 'grid grid-cols-[repeat(auto-fill,minmax(112px,1fr))] justify-items-center gap-x-2 gap-y-3'
const CAPS = ['bookend', 'type', 'notes', 'scrapbook', 'callout']
const cents = (d?: number) => (d == null ? '' : d < 0.01 ? 'under 1¢' : `about ${Math.round(d * 100)}¢`)
const clock = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`

/** A design's composition on a small canvas, at `t` (or held once it's in). */
export function MotionCanvas({ g, w, h, t, className }: { g: Graphic; w: number; h: number; t?: number; className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    let alive = true
    const draw = () => {
      const c = ref.current
      const ctx = c?.getContext('2d')
      if (!c || !ctx || !alive) return
      ctx.clearRect(0, 0, c.width, c.height)
      const d = g.shown_end - g.start
      const shown = { ...g, start: 0, end: d, shown_end: d, place: null }
      drawGraphics(ctx, c.width, c.height, [shown], t ?? Math.min(d * 0.7, (g.comp ? settledAt(g.comp) : 1) + 0.05))
    }
    draw()
    ensureGraphicFonts().then(draw)
    warmPictures([g], draw)
    return () => { alive = false }
  }, [g, t])
  return <canvas ref={ref} width={w * 2} height={h * 2} className={className} style={{ width: w, height: h }} />
}

export function MotionGallery({ data, thumb, busy, onAdd, onSuggest, onDirect }: {
  data: MotionCatalogue | null
  thumb: string | null
  busy: boolean
  onAdd: (design: string) => void
  onSuggest: () => Promise<MotionSuggest>
  /** null = the rules choose; a number = the AI may choose, up to that many dollars */
  onDirect: (aiOk: number | null) => void
}) {
  const secs = useLoop(240) * 240
  const [plan, setPlan] = useState<MotionSuggest | null>(null)
  const [why, setWhy] = useState<string | null>(null)
  const bg = thumb ? { backgroundImage: `url(${thumb})`, backgroundSize: 'cover', backgroundPosition: 'center' } : undefined
  if (!data) return null
  const ai = plan?.ai ?? data.ai
  return (
    <section className="space-y-3">
      <h3 className="text-[15px] font-medium text-zinc-100">Motion designs</h3>
      <p className="text-[13px] leading-snug text-zinc-300">
        Editorial type, pencil notes, prints of your own frames. Only a few moments ask for one; the rest stays as you filmed it.
      </p>
      {!plan ? (
        <Chip disabled={busy} onClick={() => { onSuggest().then(setPlan).catch((e: Error) => setWhy(e.message)) }}>
          <Icon name="spark" size={17} /> Show where a design fits
        </Chip>
      ) : (
        <div className="space-y-2 rounded-xl border border-line bg-panel p-3">
          <p className="text-[13px] leading-snug text-zinc-100">{plan.why}</p>
          {plan.picks.length > 0 && (
            <ul className="space-y-1">
              {plan.picks.map((p, i) => (
                <li key={i} className="flex gap-2 text-[13px] leading-snug text-zinc-300">
                  <span className="w-10 shrink-0 font-mono tabular-nums text-zinc-100">{clock(p.start)}</span>
                  <span><span className="text-zinc-100">{data.designs.find((d) => d.id === p.design)?.label}</span> · {p.why}</span>
                </li>
              ))}
            </ul>
          )}
          <div className="flex flex-wrap gap-2 pt-1">
            {plan.picks.length > 0 && <Chip on disabled={busy} onClick={() => { onDirect(null); setPlan(null) }}>Put these on</Chip>}
            {ai.on && plan.picks.length + plan.held.length > 0 && ai.most != null && (
              <Chip disabled={busy} title={`One call on the course key, ${cents(ai.most)} at most`}
                    onClick={() => { onDirect(ai.most!); setPlan(null) }}>Let AI choose · {cents(ai.most)}</Chip>
            )}
            <Chip onClick={() => setPlan(null)}>Not now</Chip>
          </div>
        </div>
      )}
      {why && <p role="status" className="rounded-lg bg-raised px-3 py-2 text-[13px] leading-snug text-zinc-100">{why}</p>}
      {CAPS.map((cap) => {
        const designs = data.designs.filter((d) => d.cap === cap)
        if (!designs.length) return null
        return (
          <div key={cap} className="space-y-2">
            <h4 className="text-[13px] text-zinc-300">{designs[0].cap_label}</h4>
            <div className={GRID}>
              {designs.map((d) => {
                const no = data.can[d.id] ?? null
                return (
                  <div key={d.id} className={cx(no && 'opacity-45')} title={no ?? d.line}>
                    <Tile on={false} label={d.label} onClick={() => { if (no) setWhy(`${d.label}: ${no}.`); else { setWhy(null); onAdd(d.id) } }}>
                      <span className="absolute inset-0" style={bg} />
                      <span className="absolute inset-0 bg-black/25" />
                      <DesignSample d={d} t={secs % (d.dur + 0.8)} />
                    </Tile>
                  </div>
                )
              })}
            </div>
          </div>
        )
      })}
      <p className="text-[13px] leading-snug text-zinc-300">
        {'Drawn by VibeCut in the preview and the export. '
          + (data.engine.ready ? 'HyperFrames is installed: each design can also be rendered by it as transparent frames.' : (data.engine.why ?? ''))}
      </p>
    </section>
  )
}

function DesignSample({ d, t }: { d: MotionDesign; t: number }) {
  if (!d.sample) return null
  const g = sampleMotion(d.id, d.sample, d.dur)
  return <MotionCanvas g={g} w={TILE_W} h={TILE_H} t={t} className="absolute inset-0 size-full" />
}

export type MotionPatch = { params?: Record<string, unknown>; size?: number; dur?: number; off?: boolean; design?: string }

export function MotionPicked({ g, data, onEdit, onSay, onDelete, onWatch, onDone, saveReady, onSave }: {
  g: Graphic
  data: MotionCatalogue | null
  onEdit: (patch: MotionPatch, label: string) => void
  /** a change in plain words; resolves to an error to show, or null */
  onSay: (text: string, aiOk: number | null) => Promise<string | null>
  onDelete: () => void; onWatch: () => void; onDone: () => void; saveReady: boolean; onSave: () => void
}) {
  const d = data?.designs.find((x) => x.id === g.design)
  const name = g.name ?? d?.label ?? 'Motion design'
  const lower = name.toLowerCase()
  const [said, setSaid] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const params = g.params ?? {}
  const size = g.size ?? 1
  const send = async (ai: boolean) => {
    const text = said.trim()
    if (!text) return
    setSending(true)
    const e = await onSay(text, ai ? data?.ai.most ?? null : null)
    setSending(false)
    setErr(e)
    if (!e) setSaid('')
  }
  return (
    <section className="space-y-3">
      <div className="flex items-center gap-3">
        <h3 className="min-w-0 flex-1 truncate text-[15px] font-medium text-zinc-100">{name} · {clock(g.start)}</h3>
        <button type="button" role="switch" aria-checked={!g.off} onClick={() => onEdit({ off: !g.off }, g.off ? `You switched the ${lower} back on` : `You switched the ${lower} off`)}
                className={cx('rounded-full px-3 py-1 text-[13px]', g.off ? 'bg-raised text-zinc-300' : 'bg-selected text-accent')}>
          {g.off ? 'Off' : 'On'}
        </button>
      </div>
      <MotionCanvas g={g} w={232} h={130} className="w-full rounded-lg bg-[#2a3440]" />
      {g.off && <p className="text-[13px] leading-snug text-zinc-300">Switched off: it stays here with everything you set, and isn't drawn or exported.</p>}
      <div><SaveChip what="design" ready={saveReady} onClick={onSave} /></div>
      {d?.params.map((p) => {
        const v = params[p.key]
        if (p.kind === 'text') {
          return (
            <Row key={p.key} label={p.label}>
              <WordsLine key={String(v ?? '')} value={String(v ?? '')} label={p.label} max={p.max ?? 60}
                         onCommit={(x) => onEdit({ params: { [p.key]: x } }, `You changed the words of the ${lower}`)} />
            </Row>
          )
        }
        if (p.kind === 'colour') {
          return (
            <Row key={p.key} label={p.label}>
              <div className="flex flex-wrap gap-2">
                {Object.entries(data!.inks).map(([n, c]) => (
                  <button key={n} type="button" title={n} aria-label={n} aria-pressed={v === c}
                          onClick={() => v !== c && onEdit({ params: { [p.key]: c } }, `You changed the colour of the ${lower}`)}
                          className={cx('size-7 shrink-0 rounded-full border border-black/20', v === c && 'ring-2 ring-accent ring-offset-2 ring-offset-panel')}
                          style={{ background: c }} />
                ))}
              </div>
            </Row>
          )
        }
        if (p.kind === 'choice') {
          return (
            <Row key={p.key} label={p.label}>
              <div className="flex flex-wrap gap-1.5">
                {p.options!.map((o) => (
                  <Chip key={o} on={v === o} onClick={() => v !== o && onEdit({ params: { [p.key]: o } }, `The ${lower}'s ${p.label.toLowerCase()} is now ${p.key === 'face' ? data!.faces[o]?.label.toLowerCase() : o}`)}>
                    {p.key === 'face' ? data!.faces[o]?.label : o}
                  </Chip>
                ))}
              </div>
            </Row>
          )
        }
        if (p.kind === 'stills') {
          return <p key={p.key} className="text-[13px] leading-snug text-zinc-300">Photos: {(v as unknown[] | undefined)?.length ?? 0} of your frames from this part of the video.</p>
        }
        return null
      })}
      <Slider label="Size" value={Math.round(size * 100)} min={40} max={300} step={10} unit="%"
              onCommit={(x) => onEdit({ size: x / 100 }, `You made the ${lower} ${x > size * 100 ? 'bigger' : 'smaller'}`)} />
      {g.dur != null && (
        <Slider label="Length" value={g.dur} min={1} max={10} step={0.5} unit=" s"
                onCommit={(x) => onEdit({ dur: x }, `You made the ${lower} ${x > g.dur! ? 'longer' : 'shorter'}`)} />
      )}
      <div className="space-y-2">
        <label className="block text-[14px] text-zinc-100" htmlFor="motion-say">Change it in your words</label>
        <div className="flex gap-2">
          <input id="motion-say" value={said} onChange={(e) => setSaid(e.target.value)} placeholder="make it say “see you soon”, slower, in cream"
                 onKeyDown={(e) => { e.stopPropagation(); if (e.key === 'Enter') { e.preventDefault(); send(false) } }}
                 className="min-w-0 flex-1 rounded-lg border border-line bg-panel px-3 py-1.5 text-[14px] text-zinc-100 outline-none focus:border-accent" />
          <Chip disabled={sending || !said.trim()} onClick={() => send(false)}>Change</Chip>
        </div>
        {err && (
          <div className="space-y-2 rounded-lg bg-raised px-3 py-2">
            <p role="status" className="text-[13px] leading-snug text-zinc-100">{err}</p>
            {data?.ai.on && data.ai.most != null && (
              <Chip disabled={sending} onClick={() => send(true)}>Ask AI · {cents(data.ai.most)}</Chip>
            )}
          </div>
        )}
      </div>
      <div className="flex flex-wrap gap-2 pt-1">
        <Chip onClick={onWatch}><Icon name="play" size={17} /> See it play</Chip>
        <Chip danger onClick={onDelete}><Icon name="trash" size={17} /> Remove</Chip>
        <Chip onClick={onDone}>Done</Chip>
      </div>
    </section>
  )
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start gap-3">
      <span className="w-24 shrink-0 pt-1 text-[14px] text-zinc-100">{label}</span>
      <div className="flex min-w-0 flex-1 items-center gap-2">{children}</div>
    </div>
  )
}

function WordsLine({ value, label, max, onCommit }: { value: string; label: string; max: number; onCommit: (v: string) => void }) {
  const [v, setV] = useState(value)
  return (
    <input value={v} maxLength={max} aria-label={label} onChange={(e) => setV(e.target.value)}
           onBlur={() => v.trim() !== value && onCommit(v.trim())}
           onKeyDown={(e) => {
             e.stopPropagation()
             if (e.key === 'Enter') { e.preventDefault(); (e.target as HTMLInputElement).blur() }
             if (e.key === 'Escape') { setV(value); setTimeout(() => (e.target as HTMLInputElement).blur()) }
           }}
           className="min-w-0 flex-1 rounded-lg border border-line bg-panel px-3 py-1.5 text-[14px] text-zinc-100 outline-none focus:border-accent" />
  )
}
