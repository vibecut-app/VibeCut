// The preview gallery (creative-gallery.html): every asset drawn by the real
// draw function, looping, in the three frame shapes, with its parameters to
// change by hand and what the registry says about it beside it. Nothing here
// is a mock-up of an asset: what plays is assetDraw.drawAsset.
//
//   creative-gallery.html                     the gallery
//   creative-gallery.html?still=<id>&frame=tall|wide|square&t=<seconds>
//                                             one asset, one frame, full window
//                                             (for a headless screenshot)

import regText from './registry.json?raw'
import { ASSET_IDS, DEFAULTS, LIFE, assetKey, drawAsset, ensureAssetFonts, picturesFor } from './assetDraw.ts'
import type { AssetId, AssetParams, ParamValue } from './assetDraw.ts'
import { SUBJECT, scene } from './scenes.ts'
import type { SceneId } from './scenes.ts'

type Param = { key: string; type: string; label: string; default: ParamValue; options?: string[]; max?: number; min?: number; from?: string; note?: string }
type Asset = { id: AssetId; collection: string; name: string; what: string; covers: string[]; life_s: number; params: Param[]; moments: string[]
  use_when: string[]; not_when: string[]; incompatible_with: string[]; needs: string[]; cost: { class: string; pictures: number }; aspects: string[]; framewide: boolean }
type Collection = { id: string; name: string; identity: string; typography: Record<string, string>; colours: Record<string, string>
  spacing: string; motion: string; pair_with: Record<string, string | number | null>; avoid: string[] }
const REG = JSON.parse(regText) as { collections: Collection[]; assets: Asset[]; cost: Record<string, string>; not_built: string[]
  existing_moves: { id: string; name: string; how: string; note: string }[] }

// which plate each asset is shown over, chosen so the asset has something to do
const OVER: Record<AssetId, SceneId> = {
  'nyc.masthead': 'street', 'nyc.location': 'street', 'kr.subtitle': 'window', 'kr.note': 'table', 'diary.timestamp': 'night',
  'diary.viewfinder': 'night', 'film.border': 'window', 'film.freeze': 'street', 'genz.arrow': 'table', 'genz.scribble': 'table',
}
const SIZES = { tall: [360, 640], wide: [640, 360], square: [440, 440] } as const
type Shape = keyof typeof SIZES
const HOLD_S = 0.9          // the plate alone between two plays, so the entrance is seen coming

function paramsFor(a: Asset, edits: AssetParams): AssetParams {
  const p: AssetParams = { ...DEFAULTS[a.id], ...edits }
  // an asset that points at something points at the plate's subject, unless the registry's default is "none"
  for (const q of a.params) if (q.type === 'point' && edits[q.key] === undefined && (q.default !== null || a.id === 'diary.viewfinder')) p[q.key] = SUBJECT[OVER[a.id]]
  return p
}

function paint(c: HTMLCanvasElement, a: Asset, p: AssetParams, el: number) {
  const ctx = c.getContext('2d')!
  ctx.setTransform(1, 0, 0, 1, 0, 0)
  ctx.drawImage(scene(OVER[a.id], c.width, c.height), 0, 0)
  drawAsset(ctx, c.width, c.height, a.id, p, el, a.life_s)
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls = '', text = ''): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag)
  if (cls) e.className = cls
  if (text) e.textContent = text
  return e
}

function card(a: Asset): HTMLElement {
  const root = el('article', 'asset')
  root.id = a.id
  const edits: AssetParams = {}
  const stage = el('div', 'stage')
  const canvases: HTMLCanvasElement[] = []
  const dpr = Math.min(2, window.devicePixelRatio || 1)
  for (const shape of ['tall', 'wide', 'square'] as Shape[]) {
    if (!a.aspects.includes(shape)) continue
    const [w, h] = SIZES[shape]
    const c = el('canvas', `frame ${shape}`)
    c.width = w * dpr; c.height = h * dpr
    c.style.width = `${w * (shape === 'tall' ? 0.72 : shape === 'wide' ? 0.62 : 0.6)}px`
    stage.append(c)
    canvases.push(c)
  }
  root.append(stage)

  const info = el('div', 'info')
  const head = el('header')
  head.append(el('h3', '', a.name), el('code', '', a.id))
  info.append(head, el('p', 'what', a.what))

  const controls = el('div', 'params')
  for (const q of a.params) {
    if (q.type === 'point') continue
    const row = el('label')
    row.append(el('span', '', q.label))
    if (q.type === 'choice') {
      const s = el('select')
      for (const o of q.options ?? []) { const op = el('option', '', o); op.value = o; s.append(op) }
      s.value = String(q.default)
      s.onchange = () => { edits[q.key] = s.value }
      row.append(s)
    } else if (q.type === 'bool') {
      const i = el('input'); i.type = 'checkbox'; i.checked = Boolean(q.default)
      i.onchange = () => { edits[q.key] = i.checked }
      row.append(i)
    } else if (q.type === 'number') {
      const i = el('input'); i.type = 'range'; i.min = String(q.min ?? 0); i.max = String(q.max ?? 1); i.step = '0.01'; i.value = String(q.default)
      i.oninput = () => { edits[q.key] = Number(i.value) }
      row.append(i)
    } else {
      const i = el('input'); i.type = 'text'; i.value = String(q.default ?? ''); if (q.max) i.maxLength = q.max
      i.oninput = () => { edits[q.key] = i.value }
      row.append(i)
    }
    controls.append(row)
  }
  info.append(controls)

  const facts = el('dl')
  const fact = (k: string, v: string) => { facts.append(el('dt', '', k), el('dd', '', v)) }
  fact('Use when', a.use_when.join(' · '))
  fact('Not when', a.not_when.join(' · '))
  fact('Never with', a.incompatible_with.join(' · '))
  if (a.needs.length) fact('Needs', a.needs.join(', ').replaceAll('_', ' '))
  const costDd = el('dd')
  facts.append(el('dt', '', 'Rendering cost'), costDd)
  fact('Frames', a.aspects.map((s) => ({ tall: '9:16', wide: '16:9', square: '1:1' })[s]).join(' · '))
  info.append(facts)
  root.append(info)

  const start = performance.now()
  // off-screen cards rest; until the browser says which those are, every card plays
  let seen = true
  new IntersectionObserver((es) => { seen = es.some((e) => e.isIntersecting) }, { rootMargin: '200px' }).observe(root)
  let lastCost = ''
  const show = (t: number) => {
    const p = paramsFor(a, edits)
    for (const c of canvases) paint(c, a, p, t)
    const n = picturesFor(a.id, p, a.life_s)
    const cost = `${a.cost.class.replace('_', ' ')}: ${n} pictures for ${a.life_s} s at 30 fps (${Math.round((100 * n) / (a.life_s * 30))}% of its frames). ${REG.cost[a.cost.class]}`
    if (cost !== lastCost) { costDd.textContent = cost; lastCost = cost }
  }
  // a still of it fully in, at once: a tab that isn't being watched gets no animation frames
  show(a.life_s * 0.7)
  const tick = (now: number) => {
    if (seen) show(((now - start) / 1000) % (a.life_s + HOLD_S) - HOLD_S / 2)
    requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
  return root
}

function collection(c: Collection): HTMLElement {
  const sec = el('section', 'collection')
  sec.id = c.id
  const head = el('div', 'chead')
  const left = el('div')
  left.append(el('h2', '', c.name), el('p', 'identity', c.identity))
  const sw = el('div', 'swatches')
  for (const [name, hex] of Object.entries(c.colours)) {
    const s = el('span', 'swatch')
    const chip = el('i'); chip.style.background = hex
    s.append(chip, el('b', '', name), el('em', '', hex))
    sw.append(s)
  }
  left.append(sw)
  const right = el('dl', 'rules')
  const rule = (k: string, v: string) => { right.append(el('dt', '', k), el('dd', '', v)) }
  rule('Type', Object.entries(c.typography).filter(([k]) => k !== 'licence').map(([k, v]) => `${k}: ${v}`).join(' · '))
  rule('Spacing', c.spacing)
  rule('Motion', c.motion)
  rule('Goes with', Object.entries(c.pair_with).filter(([, v]) => v !== null && v !== 0).map(([k, v]) => `${k}: ${v}`).join(' · '))
  rule('Avoid', c.avoid.join(' · '))
  head.append(left, right)
  sec.append(head)
  for (const a of REG.assets.filter((x) => x.collection === c.id)) sec.append(card(a))
  return sec
}

async function still(id: AssetId, shape: Shape, t: number) {
  const a = REG.assets.find((x) => x.id === id)
  if (!a) return
  document.body.className = 'still'
  const [w, h] = shape === 'tall' ? [1080, 1920] : shape === 'wide' ? [1920, 1080] : [1080, 1080]
  const c = el('canvas')
  c.width = w; c.height = h
  c.style.width = `${w / 2}px`
  document.body.replaceChildren(c)
  paint(c, a, paramsFor(a, {}), t)
  document.title = `ready ${id}`
}

/** Several assets side by side at one moment of their lives (`t` = share of life, 0–1): for looking closely. */
function sheet(ids: AssetId[], shape: Shape, share: number) {
  document.body.className = 'still'
  const row = el('div')
  row.style.cssText = 'display:flex;gap:10px;height:100vh;padding:10px;box-sizing:border-box;align-items:center;justify-content:center'
  const [w, h] = shape === 'tall' ? [1080, 1920] : shape === 'wide' ? [1920, 1080] : [1080, 1080]
  for (const id of ids) {
    const a = REG.assets.find((x) => x.id === id)
    if (!a) continue
    const c = el('canvas')
    c.width = w; c.height = h
    c.style.cssText = `max-height:100%;max-width:${Math.floor(98 / ids.length)}vw;min-width:0`
    row.append(c)
    paint(c, a, paramsFor(a, {}), share * a.life_s)
  }
  document.body.replaceChildren(row)
  document.title = 'ready sheet'
}

async function main() {
  await ensureAssetFonts()
  const q = new URLSearchParams(location.search)
  const many = q.get('sheet')
  if (many) return sheet(many.split(',') as AssetId[], (q.get('frame') as Shape) || 'tall', Number(q.get('t') ?? 0.7))
  const one = q.get('still') as AssetId | null
  if (one && ASSET_IDS.includes(one)) return still(one, (q.get('frame') as Shape) || 'tall', Number(q.get('t') ?? LIFE[one] * 0.7))
  const app = document.getElementById('app')!
  const nav = el('nav')
  for (const c of REG.collections) { const l = el('a', '', c.name); l.href = `#${c.id}`; nav.append(l) }
  app.append(nav)
  for (const c of REG.collections) app.append(collection(c))
  const foot = el('section', 'foot')
  foot.append(el('h2', '', 'Already in the editor, not redrawn here'))
  const ul = el('ul')
  for (const m of REG.existing_moves) { const li = el('li'); li.append(el('b', '', m.name), document.createTextNode(` — ${m.how}. ${m.note}`)); ul.append(li) }
  foot.append(ul, el('h2', '', 'Not built yet'), el('p', '', REG.not_built.join(' · ')))
  app.append(foot)
  if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView()
}
void main()
// the export key is part of what the gallery can be asked about from the console
;(window as unknown as { assetKey: typeof assetKey }).assetKey = assetKey
