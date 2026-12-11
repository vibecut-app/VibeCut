import { useEffect, useRef, useState } from 'react'
import { isLibrary, libraryFont, registerLibraryFont, type CaptionFont } from '../captionFonts'
import { cx } from '../ui'

// The whole Google Fonts library for captions (fontlib.py; sarah, 2026-12-11:
// "is there a font library?", then "The whole library"). About 1,900 openly
// licensed families: searched by name, filtered by kind, sorted by what's
// popular, trending or new. Each name is drawn in its own letters; a font's
// files are fetched the first time it shows and kept on this Mac.

type LibFont = { id: string; family: string; category: string; cjk?: boolean }

// A first shelf of faces that read like the vlogs and edits she means
// (chosen by eye, none measured): soft serifs, editorial sans, hands,
// a typewriter and a camera's digits, and a few Chinese faces.
const FOR_VLOGS: LibFont[] = [
  ['instrument-serif', 'Instrument Serif', 'serif'], ['dm-serif-display', 'DM Serif Display', 'serif'],
  ['fraunces', 'Fraunces', 'serif'], ['gloock', 'Gloock', 'serif'], ['young-serif', 'Young Serif', 'serif'],
  ['cormorant-garamond', 'Cormorant Garamond', 'serif'], ['syne', 'Syne', 'sans-serif'],
  ['unbounded', 'Unbounded', 'display'], ['space-grotesk', 'Space Grotesk', 'sans-serif'],
  ['bricolage-grotesque', 'Bricolage Grotesque', 'sans-serif'], ['inter-tight', 'Inter Tight', 'sans-serif'],
  ['manrope', 'Manrope', 'sans-serif'], ['outfit', 'Outfit', 'sans-serif'], ['homemade-apple', 'Homemade Apple', 'handwriting'],
  ['la-belle-aurore', 'La Belle Aurore', 'handwriting'], ['nanum-pen-script', 'Nanum Pen Script', 'handwriting'],
  ['special-elite', 'Special Elite', 'display'], ['vt323', 'VT323', 'monospace'], ['space-mono', 'Space Mono', 'monospace'],
  ['major-mono-display', 'Major Mono Display', 'monospace'], ['ma-shan-zheng', 'Ma Shan Zheng', 'handwriting'],
  ['lxgw-wenkai-tc', 'LXGW WenKai TC', 'handwriting'], ['zcool-xiaowei', 'ZCOOL XiaoWei', 'serif'],
  ['noto-serif-sc', 'Noto Serif SC', 'serif'],
].map(([id, family, category]) => ({ id: `gf:${id}`, family, category, cjk: /^(ma-shan|lxgw|zcool|noto-serif-sc)/.test(id) }))

const KINDS: [string, string][] = [['', 'All'], ['serif', 'Serif'], ['sans-serif', 'Sans'], ['display', 'Display'],
  ['handwriting', 'Handwriting'], ['monospace', 'Mono'], ['chinese', '中文']]
const SORTS: [string, string][] = [['popular', 'Popular'], ['trending', 'Trending'], ['new', 'New']]

const RECENT = 'vc.fonts.recent'
export function recentFonts(): LibFont[] {
  try { return (JSON.parse(localStorage.getItem(RECENT) ?? '[]') as LibFont[]).filter((f) => isLibrary(f.id)).slice(0, 8) } catch { return [] }
}
function remember(f: LibFont) {
  try { localStorage.setItem(RECENT, JSON.stringify([f, ...recentFonts().filter((x) => x.id !== f.id)].slice(0, 8))) } catch { /* private mode */ }
}

export const asCaptionFont = (f: LibFont): CaptionFont => libraryFont(f.id, f.family, f.category)

/** One name in its own letters: the font is registered when the tile shows. */
export function LibTile({ f, on, onPick }: { f: LibFont; on: boolean; onPick: () => void }) {
  const ref = useRef<HTMLButtonElement>(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el || seen) return
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { setSeen(true); io.disconnect() } })
    io.observe(el)
    return () => io.disconnect()
  }, [seen])
  useEffect(() => { if (seen) registerLibraryFont(f.id).catch(() => undefined) }, [seen, f.id])
  const face = asCaptionFont(f)
  return (
    <button ref={ref} type="button" title={f.family} aria-label={f.family} aria-pressed={on} onClick={onPick}
            className={cx('flex h-14 min-w-0 flex-col items-center justify-center rounded-lg border px-2 text-center',
              on ? 'border-accent ring-2 ring-accent ring-offset-2 ring-offset-panel' : 'border-black/15 hover:brightness-125')}
            style={{ background: '#1d1d22' }}>
      <span className="w-full truncate leading-[1.15] text-white" style={{ fontFamily: seen ? face.family : undefined, fontSize: f.family.length > 14 ? 15 : 18 }}>
        {f.cjk ? '你好 vlog' : f.family}
      </span>
      {f.cjk && <span className="w-full truncate text-[10px] text-zinc-400">{f.family}</span>}
    </button>
  )
}

export function FontLibrary({ value, onPick, onClose }: { value: string | null; onPick: (f: CaptionFont) => void; onClose: () => void }) {
  const [q, setQ] = useState('')
  const [kind, setKind] = useState('')
  const [sort, setSort] = useState('popular')
  const [fonts, setFonts] = useState<LibFont[]>([])
  const [total, setTotal] = useState(0)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const browsing = !q.trim() && !kind && sort === 'popular'

  const load = async (offset: number) => {
    setBusy(true)
    try {
      const p = new URLSearchParams({ q: q.trim(), sort, offset: String(offset), ...(kind ? { category: kind } : {}) })
      const r = await fetch(`/api/fonts/library?${p}`)
      const d = await r.json()
      if (!r.ok) throw new Error(d.detail ?? 'The font library didn’t answer.')
      setErr(null)
      setTotal(d.total)
      setFonts((old) => (offset ? [...old, ...d.fonts] : d.fonts))
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    const t = window.setTimeout(() => load(0), q ? 250 : 0)
    return () => window.clearTimeout(t)
  }, [q, kind, sort]) // eslint-disable-line react-hooks/exhaustive-deps

  const pick = (f: LibFont) => { remember(f); onPick(asCaptionFont(f)) }
  const chip = (on: boolean) => cx('rounded-full border px-2.5 py-0.5 text-[12px]',
    on ? 'border-accent bg-raised text-zinc-100' : 'border-line text-zinc-400 hover:text-zinc-200')

  return (
    <div className="mt-3 rounded-xl border border-line bg-panel p-3">
      <div className="mb-2 flex items-center justify-between">
        <div className="text-[13px] font-semibold text-zinc-100">Font library</div>
        <button type="button" onClick={onClose} className="text-[12px] text-muted hover:text-zinc-200">Done</button>
      </div>
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search 1,900 free fonts"
             className="mb-2 w-full rounded-md border border-line bg-raised px-2.5 py-1.5 text-[13px] text-zinc-100 outline-none focus:border-accent" />
      <div className="mb-1.5 flex flex-wrap gap-1.5" role="radiogroup" aria-label="Kind">
        {KINDS.map(([k, n]) => <button key={k} type="button" role="radio" aria-checked={kind === k} onClick={() => setKind(k)} className={chip(kind === k)}>{n}</button>)}
      </div>
      <div className="mb-2.5 flex flex-wrap gap-1.5" role="radiogroup" aria-label="Order">
        {SORTS.map(([k, n]) => <button key={k} type="button" role="radio" aria-checked={sort === k} onClick={() => setSort(k)} className={chip(sort === k)}>{n}</button>)}
      </div>
      {browsing && (
        <>
          <div className="mb-1.5 text-[12px] text-muted">Picked for vlogs</div>
          <div className="mb-3 grid grid-cols-2 gap-2">
            {FOR_VLOGS.map((f) => <LibTile key={f.id} f={f} on={value === f.id} onPick={() => pick(f)} />)}
          </div>
          <div className="mb-1.5 text-[12px] text-muted">Most used</div>
        </>
      )}
      {err && <p className="mb-2 text-[12px] text-amber-300">{err}</p>}
      <div className="grid max-h-[420px] grid-cols-2 gap-2 overflow-y-auto pr-0.5">
        {fonts.map((f) => <LibTile key={f.id} f={f} on={value === f.id} onPick={() => pick(f)} />)}
      </div>
      {!err && !busy && fonts.length === 0 && <p className="mt-2 text-[12px] text-muted">No font by that name.</p>}
      {fonts.length < total && (
        <button type="button" disabled={busy} onClick={() => load(fonts.length)}
                className="mt-2 w-full rounded-md border border-line py-1.5 text-[12px] text-zinc-300 hover:bg-raised">
          {busy ? 'Loading…' : `Show more (${total - fonts.length} left)`}
        </button>
      )}
      <p className="mt-2 text-[11px] text-muted">Google Fonts, all under open licences that allow them in your videos. A font is fetched the first time it shows, then kept on this Mac.</p>
    </div>
  )
}
