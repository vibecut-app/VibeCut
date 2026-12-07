import { Button } from '../ui'
import { TOOLS, type ShowTool } from '../makeShow'

// Watch it edit (makeShow.ts): the one line above the timeline saying what
// VibeCut is doing, how far along it is, and Skip. Under it, the editor's
// tools, the one in hand lit (sarah, 2026-12-03: "you can see tools used such
// as cut and trim ... as if ai is using the tools like an editor"), and once
// it has watched its cut back, the taste model's reading against the first
// cut. The whole page is covered by a clear layer, so nothing can be clicked
// or typed into while the moves play: the edit has already landed, and is the
// creator's the moment it's done or skipped.
export function ShowBar({ say, k, n, onSkip, tool = null, score = null }: {
  say: string; k: number; n: number; onSkip: () => void
  tool?: ShowTool | null
  score?: { now: number; base: number; gain: number } | null
}) {
  return (
    <>
      <div className="fixed inset-0 z-[60] cursor-progress" aria-hidden onPointerDown={(e) => e.preventDefault()} />
      <div className="relative z-[61] my-1.5 flex shrink-0 flex-col gap-1.5 rounded-2xl border border-line bg-panel px-4 py-2 shadow-sm">
        <div className="flex items-center gap-3">
          <span className="relative flex size-2.5 shrink-0" aria-hidden>
            <span className="absolute inline-flex size-full rounded-full bg-accent opacity-60 motion-safe:animate-ping" />
            <span className="relative inline-flex size-2.5 rounded-full bg-accent" />
          </span>
          <div className="min-w-0 flex-1">
            <p role="status" aria-live="polite" className="truncate font-serif text-[17px] text-zinc-100">{say}…</p>
            <div className="mt-1 h-0.5 overflow-hidden rounded-full bg-raised" aria-hidden>
              <div className="h-full rounded-full bg-accent transition-[width] duration-300" style={{ width: `${Math.round(((k + 1) / Math.max(1, n)) * 100)}%` }} />
            </div>
          </div>
          {score && (
            <span className="hidden shrink-0 items-center gap-1.5 text-[13px] tabular-nums text-muted sm:flex"
                  title="How much the cut now reads like the good vlogs the taste model learned from, against the first cut. Only the change means anything.">
              Taste check
              <span className={score.gain > 0.005 ? 'font-medium text-emerald-300' : 'text-zinc-300'}>
                {score.gain > 0.005 ? `+${score.gain.toFixed(2)}` : '±0'}
              </span>
            </span>
          )}
          <Button size="sm" onClick={onSkip} title="Go straight to the finished video (Esc)">Skip</Button>
        </div>
        <div className="flex flex-wrap items-center gap-1" aria-label="The editor's tools">
          {TOOLS.map((t) => (
            <span key={t.id} data-show-tool={t.id}
                  className={`rounded-md px-2 py-0.5 text-[12px] transition-colors duration-200 ${tool === t.id
                    ? 'bg-accent font-medium text-zinc-900 shadow-[0_0_0_2px_rgba(199,181,255,0.35)]' : 'text-zinc-500'}`}>
              {t.label}
            </span>
          ))}
        </div>
      </div>
    </>
  )
}
