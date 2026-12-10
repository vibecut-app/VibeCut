import { useEffect, type ButtonHTMLAttributes, type ReactNode } from 'react'

// The few controls every screen is built from, so they all look and behave
// the same. Tokens live in index.css (Focal plane: ink / panel / raised /
// line / muted / accent / frost / selected). One face, Space Grotesk; mono
// (JetBrains Mono) only for real numbers.

export const cx = (...xs: (string | false | null | undefined)[]) => xs.filter(Boolean).join(' ')

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger'
const VARIANT: Record<Variant, string> = {
  primary: 'bg-frost font-medium text-accent-ink hover:bg-frost-hover active:bg-[#cdd6e0]',
  secondary: 'border border-line bg-panel text-zinc-100 hover:bg-raised active:bg-zinc-800',
  ghost: 'text-zinc-300 hover:bg-raised hover:text-zinc-100',
  danger: 'border border-rose-300/30 bg-panel text-rose-300 hover:bg-rose-500/8',
}
const SIZE = { sm: 'h-7 px-2.5 text-[13px]', md: 'h-8 px-3 text-[13px]', lg: 'h-10 px-4 text-[14px]' } as const

export function Button({ variant = 'secondary', size = 'md', className, ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: keyof typeof SIZE }) {
  return <button type="button" {...props}
                 className={cx('inline-flex shrink-0 items-center justify-center gap-1.5 rounded-md leading-none whitespace-nowrap transition-colors duration-150 disabled:cursor-default disabled:opacity-40 disabled:hover:bg-transparent',
                   VARIANT[variant], SIZE[size], variant === 'primary' && 'disabled:hover:bg-frost', variant === 'secondary' && 'disabled:hover:bg-panel', className)} />
}

export const inputCls = 'w-full rounded-md border border-line bg-panel px-3 py-2 text-[13px] text-zinc-100 outline-none transition-colors placeholder:text-zinc-500 hover:border-zinc-700 focus:border-accent focus:ring-2 focus:ring-accent/15 disabled:opacity-50'

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="text-[13px] font-medium text-zinc-200">{label}</span>
      <div className="mt-1.5">{children}</div>
      {hint && <span className="mt-1 block text-[12px] text-muted">{hint}</span>}
    </label>
  )
}

/** A choice among a few words; one or many. A segmented row, not pills. */
export function Pills({ values, selected, onPick, disabled }: {
  values: readonly string[]; selected: string[]; onPick: (v: string) => void; disabled?: boolean
}) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {values.map((v) => (
        <button key={v} type="button" disabled={disabled} aria-pressed={selected.includes(v)} onClick={() => onPick(v)}
                className={cx('h-7 rounded-md border px-2.5 text-[13px] transition-colors duration-150',
                  selected.includes(v) ? 'border-accent/40 bg-selected text-accent' : 'border-line bg-panel text-zinc-200 hover:bg-raised')}>
          {v}
        </button>
      ))}
    </div>
  )
}

type Tone = 'info' | 'ok' | 'warn' | 'bad'
const TONE: Record<Tone, string> = {
  info: 'border-line bg-raised text-zinc-200',
  ok: 'border-emerald-300/25 bg-emerald-500/8 text-emerald-200',
  warn: 'border-amber-300/30 bg-amber-400/10 text-amber-200',
  bad: 'border-rose-300/30 bg-rose-500/8 text-rose-200',
}
export function Notice({ tone = 'info', children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return <div role={tone === 'bad' ? 'alert' : undefined} className={cx('rounded-md border px-3 py-2 text-[13px] leading-snug', TONE[tone], className)}>{children}</div>
}

export function Progress({ frac, tone = 'accent', className }: { frac: number; tone?: 'accent' | 'bad'; className?: string }) {
  return (
    <div className={cx('h-1 overflow-hidden rounded-full bg-zinc-800', className)}>
      <div className={cx('h-full rounded-full transition-[width] duration-300', tone === 'bad' ? 'bg-rose-400' : 'bg-accent')}
           style={{ width: `${Math.max(0, Math.min(1, frac)) * 100}%` }} />
    </div>
  )
}

/** One modal shell: dims the app, closes on Escape or a click outside (unless busy). */
export function Dialog({ title, sub, onClose, busy, width = 480, children, footer, id = 'dialog-title' }: {
  title: ReactNode; sub?: ReactNode; onClose: () => void; busy?: boolean; width?: number
  children: ReactNode; footer?: ReactNode; id?: string
}) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !busy) onClose() }
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [busy, onClose])
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 p-4"
         onPointerDown={(e) => { if (e.target === e.currentTarget && !busy) onClose() }}>
      <div role="dialog" aria-labelledby={id} style={{ width, maxWidth: 'calc(100vw - 32px)' }}
           className="flex max-h-[92vh] flex-col rounded-xl border border-line bg-panel shadow-xl shadow-black/20">
        <div className="flex shrink-0 items-start gap-3 px-6 pt-6">
          <div className="min-w-0 flex-1">
            <h2 id={id} className="text-[18px] font-semibold leading-tight tracking-[-0.01em] text-zinc-100">{title}</h2>
            {sub && <p className="mt-1 text-[13px] leading-snug text-muted">{sub}</p>}
          </div>
          <button type="button" aria-label="Close" disabled={busy} onClick={onClose}
                  className="grid size-7 shrink-0 place-items-center rounded-md text-muted hover:bg-raised hover:text-zinc-100 disabled:opacity-30"><svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" aria-hidden><path d="M4 4l8 8M12 4l-8 8" /></svg></button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto px-6 pb-6 pt-4">{children}</div>
        {footer && <div className="flex shrink-0 flex-wrap items-center justify-end gap-2 border-t border-line px-6 py-4">{footer}</div>}
      </div>
    </div>
  )
}

/** The wordmark: VIBECUT in wide-set capitals, beside the symbol (Mark). */
export function Wordmark({ className }: { className?: string }) {
  return <span className={cx('text-[13px] font-medium uppercase leading-none tracking-[0.3em] text-zinc-50', className)} aria-label="VibeCut">Vibecut</span>
}

/** Viewfinder brackets: four corners around whatever they sit in (a
 *  positioned parent). They mark what is selected, and close in a little on
 *  hover when the parent has `group`. Placed by an [inset:…] class. */
export function Brackets({ className, size = 14 }: { className?: string; size?: number }) {
  const c = 'absolute border-current transition-all duration-200 ease-out'
  const s = { width: size, height: size }
  return (
    <span aria-hidden className={cx('pointer-events-none absolute', /inset/.test(className ?? '') ? '' : '[inset:-6px]', className)}>
      <span className={cx(c, 'left-0 top-0 border-l-[1.5px] border-t-[1.5px]')} style={s} />
      <span className={cx(c, 'right-0 top-0 border-r-[1.5px] border-t-[1.5px]')} style={s} />
      <span className={cx(c, 'bottom-0 left-0 border-b-[1.5px] border-l-[1.5px]')} style={s} />
      <span className={cx(c, 'bottom-0 right-0 border-b-[1.5px] border-r-[1.5px]')} style={s} />
    </span>
  )
}

/** A section heading inside a panel: sentence case, readable, no shouting. */
export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cx('text-[13px] font-semibold text-zinc-200', className)}>{children}</span>
}

export function Spinner({ className }: { className?: string }) {
  return <span className={cx('inline-block size-3 animate-spin rounded-full border-[1.5px] border-accent/25 border-t-accent align-middle', className)} aria-hidden />
}

/** Confirm before something that is hard to take back. A little larger and
 *  heavier than other dialogs (sarah, 2026-11-09: "slightly bigger and the
 *  fonts more readable by bolding"): it is read once, carefully. */
export function Confirm({ title, text, action, danger, onYes, onNo }: {
  title: string; text: ReactNode; action: string; danger?: boolean; onYes: () => void; onNo: () => void
}) {
  return (
    <Dialog title={<span className="text-[20px]">{title}</span>} onClose={onNo} width={440} id="confirm-title"
            footer={<>
              <Button variant="ghost" size="lg" onClick={onNo}>Keep it</Button>
              <Button variant={danger ? 'danger' : 'primary'} size="lg" className="font-medium" onClick={onYes}>{action}</Button>
            </>}>
      <p className="text-[14px] leading-relaxed text-zinc-200">{text}</p>
    </Dialog>
  )
}

export const ago = (t: number): string => {
  const s = Math.max(0, Date.now() / 1000 - t)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  if (s < 7 * 86400) return `${Math.floor(s / 86400)} d ago`
  return new Date(t * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}
