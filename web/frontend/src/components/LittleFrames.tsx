import { useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { bringForward, lean, SLOTS } from '../littleFrames'
import { Brackets } from '../ui'
import './littleFrames.css'

// Home's right side for someone signed out (sarah, 2026-12-12): instead of a
// film of the owner's, a few camera frames float there, each holding a small
// drawn moment of an ordinary day (a sleepy moon, a little cloud, a flower,
// morning coffee, a sunset). They lean with the cursor, blink, wake when
// touched, and the one picked comes into focus while the rest move round it.
// Drawn in SVG and CSS here, nothing fetched; nothing to do with anyone's
// footage or the editing.

const ICE = '#b8cde2', CREAM = '#efe6d6', SAGE = '#a7b9a1', SAGE_D = '#7f957c', BLUSH = '#e6bfbb', INK = '#1a2430', SNOW = '#f3f5f7'

type Art = (p: { id: string }) => ReactNode
const Face = ({ children }: { children: ReactNode }) => <g className="ff-look">{children}</g>
const line = { fill: 'none', stroke: INK, strokeWidth: 2, strokeLinecap: 'round' as const }

const Moon: Art = ({ id }) => (
  <svg viewBox="0 0 160 200" aria-hidden>
    <defs>
      <linearGradient id={`${id}s`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#18222f" /><stop offset="1" stopColor="#253445" /></linearGradient>
      <mask id={`${id}m`}><rect x="-60" y="-60" width="120" height="120" fill="#fff" /><circle cx="19" cy="-15" r="35" fill="#000" /></mask>
    </defs>
    <rect width="160" height="200" fill={`url(#${id}s)`} />
    {[[24, 30, 0], [132, 24, 1.1], [116, 64, 2.2], [30, 118, .6], [140, 142, 1.7], [18, 166, 2.6], [70, 22, 1.4]].map(([x, y, d]) => (
      <circle key={`${x}`} cx={x} cy={y} r={1.2} fill={ICE} className="ff-twinkle" style={{ animationDelay: `${d}s` }} />
    ))}
    <g transform="translate(78 98)">
      <circle r="40" fill={CREAM} mask={`url(#${id}m)`} />
      <Face>
        <path className="ff-asleep" d="M-29 -3 q5 4 10 0" {...line} />
        <g className="ff-awake"><circle cx="-24" cy="-3" r="2.8" fill={INK} /><circle cx="-23" cy="-4" r=".9" fill={SNOW} /></g>
        <circle cx="-24" cy="9" r="4.2" fill={BLUSH} opacity=".85" />
        <path d="M-17 17 q3 2.4 6 0" {...line} strokeWidth={1.7} />
      </Face>
    </g>
    {[0, 1.4, 2.8].map((d) => (
      <path key={d} className="ff-z" style={{ animationDelay: `${d}s` }} d="M104 62 h7 l-7 8 h7" fill="none" stroke={ICE} strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    ))}
    <ellipse cx="54" cy="194" rx="74" ry="16" fill="#2c3c4f" />
    <ellipse cx="132" cy="198" rx="50" ry="12" fill="#2f4054" />
  </svg>
)

const Cloud: Art = ({ id }) => (
  <svg viewBox="0 0 160 200" aria-hidden>
    <defs><linearGradient id={`${id}s`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#8aa2b8" /><stop offset="1" stopColor="#b6c7d6" /></linearGradient></defs>
    <rect width="160" height="200" fill={`url(#${id}s)`} />
    <circle cx="124" cy="46" r="15" fill={CREAM} opacity=".85" />
    <path d="M0 176 q40 -20 80 -5 t80 -7 V200 H0z" fill={SAGE} opacity=".6" />
    <g className="ff-drift">
      <g transform="translate(78 100)">
        <ellipse cx="0" cy="30" rx="44" ry="5" fill="#6f879d" opacity=".35" />
        <g fill={SNOW}>
          <circle cx="-30" cy="6" r="21" /><circle cx="0" cy="-8" r="29" /><circle cx="29" cy="7" r="20" />
          <rect x="-50" y="4" width="100" height="22" rx="11" />
        </g>
        <Face>
          <g className="ff-blink" style={{ '--blink': '4.6s' } as CSSProperties}>
            <ellipse cx="-11" cy="3" rx="2.6" ry="3.3" fill={INK} /><ellipse cx="11" cy="3" rx="2.6" ry="3.3" fill={INK} />
          </g>
          <circle cx="-21" cy="11" r="4" fill={BLUSH} opacity=".8" /><circle cx="21" cy="11" r="4" fill={BLUSH} opacity=".8" />
          <path className="ff-asleep" d="M-5 12 q5 4.5 10 0" {...line} strokeWidth={1.8} />
          <path className="ff-awake" d="M-7 11 q7 8 14 0 z" fill={INK} stroke={INK} strokeWidth="1.2" strokeLinejoin="round" />
        </Face>
        <path className="ff-pop" d="M42 -30 l2 5 5 2 -5 2 -2 5 -2 -5 -5 -2 5 -2z" fill={CREAM} />
      </g>
    </g>
  </svg>
)

const Flower: Art = ({ id }) => (
  <svg viewBox="0 0 160 200" aria-hidden>
    <defs><linearGradient id={`${id}s`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#26332f" /><stop offset="1" stopColor="#3a4c44" /></linearGradient></defs>
    <rect width="160" height="200" fill={`url(#${id}s)`} />
    {[[40, 150, 0], [118, 160, 2.5], [96, 120, 4.6]].map(([x, y, d]) => (
      <circle key={x} cx={x} cy={y} r="1.4" fill={CREAM} className="ff-pollen" style={{ animationDelay: `${d}s` }} />
    ))}
    <path d="M0 170 q80 -14 160 0 V200 H0z" fill="#536657" />
    <g className="ff-sway">
      <path d="M80 172 C77 152 84 130 80 104" fill="none" stroke={SAGE_D} strokeWidth="3" strokeLinecap="round" />
      <path d="M80 152 q-20 -3 -24 -17 q17 0 24 15z" fill={SAGE} />
      <path d="M81 138 q17 -6 23 -19 q-17 2 -23 17z" fill={SAGE} />
      <g className="ff-lift">
        <g transform="translate(80 96)">
          {[0, 60, 120, 180, 240, 300].map((a) => <ellipse key={a} rx="9" ry="14" cy="-15" fill={BLUSH} transform={`rotate(${a})`} />)}
          <circle r="13" fill={CREAM} />
          <Face>
            <g className="ff-asleep"><path d="M-7 -1 q2.5 -3 5 0" {...line} strokeWidth={1.6} /><path d="M2 -1 q2.5 -3 5 0" {...line} strokeWidth={1.6} /></g>
            <g className="ff-awake"><circle cx="-4.5" cy="-1" r="1.9" fill={INK} /><circle cx="4.5" cy="-1" r="1.9" fill={INK} /></g>
            <path d="M-3 4 q3 3 6 0" {...line} strokeWidth={1.5} />
          </Face>
        </g>
      </g>
    </g>
  </svg>
)

const Coffee: Art = ({ id }) => (
  <svg viewBox="0 0 160 200" aria-hidden>
    <defs><linearGradient id={`${id}s`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#d8cebd" /><stop offset="1" stopColor="#e8e0d2" /></linearGradient></defs>
    <rect width="160" height="200" fill={`url(#${id}s)`} />
    <rect x="18" y="22" width="44" height="54" rx="2" fill="#efe9de" opacity=".7" />
    <path d="M40 22 v54 M18 49 h44" stroke="#d8cebd" strokeWidth="2" />
    <rect y="160" width="160" height="40" fill="#c8bba6" />
    {[68, 80, 92].map((x, i) => (
      <path key={x} className="ff-steam" style={{ animationDelay: `${i * 1.1}s` }} d={`M${x} 100 q-5 -8 0 -15 q5 -7 0 -14`} fill="none" stroke={SNOW} strokeWidth="2.4" strokeLinecap="round" />
    ))}
    <ellipse cx="80" cy="161" rx="42" ry="7" fill={SNOW} stroke="#b6aa95" strokeWidth="1" />
    <path d="M108 122 q17 0 17 14 q0 14 -17 14" fill="none" stroke={ICE} strokeWidth="6" />
    <rect x="50" y="108" width="60" height="52" rx="11" fill={ICE} />
    <ellipse cx="80" cy="110" rx="30" ry="5" fill="#9fb6cb" /><ellipse cx="80" cy="110.5" rx="25" ry="3.4" fill="#7d6858" />
    <g transform="translate(80 136)">
      <Face>
        <g className="ff-asleep"><path d="M-13 -2 h7" {...line} /><path d="M6 -2 h7" {...line} /></g>
        <g className="ff-awake"><circle cx="-9.5" cy="-2" r="2.6" fill={INK} /><circle cx="9.5" cy="-2" r="2.6" fill={INK} /></g>
        <circle cx="-15" cy="6" r="3.6" fill={BLUSH} opacity=".85" /><circle cx="15" cy="6" r="3.6" fill={BLUSH} opacity=".85" />
        <ellipse className="ff-asleep" cy="7" rx="2" ry="2.3" fill={INK} />
        <path className="ff-awake" d="M-4 5 q4 4 8 0" {...line} strokeWidth={1.7} />
      </Face>
    </g>
  </svg>
)

const Sunset: Art = ({ id }) => (
  <svg viewBox="0 0 160 200" aria-hidden>
    <defs>
      <linearGradient id={`${id}s`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#243041" /><stop offset=".62" stopColor="#4c5b6d" /><stop offset="1" stopColor="#ad9596" /></linearGradient>
      <clipPath id={`${id}c`}><rect width="160" height="134" /></clipPath>
    </defs>
    <rect width="160" height="134" fill={`url(#${id}s)`} />
    <path d="M30 58 q3 -3 6 0 q3 -3 6 0 M48 70 q2.4 -2.4 4.8 0 q2.4 -2.4 4.8 0" fill="none" stroke={INK} strokeWidth="1.4" strokeLinecap="round" opacity=".7" />
    <g clipPath={`url(#${id}c)`}>
      <g className="ff-rise">
        <g transform="translate(80 128)">
          <circle r="27" fill={BLUSH} />
          <Face>
            <g className="ff-asleep"><path d="M-12 -9 q4 3 8 0" {...line} /><path d="M4 -9 q4 3 8 0" {...line} /></g>
            <g className="ff-awake"><circle cx="-8" cy="-9" r="2.4" fill={INK} /><circle cx="8" cy="-9" r="2.4" fill={INK} /></g>
            <path d="M-4 -1 q4 3.5 8 0" {...line} strokeWidth={1.7} />
          </Face>
        </g>
      </g>
    </g>
    <rect y="134" width="160" height="66" fill="#26364a" />
    {[[80, 144, 34], [80, 154, 24], [80, 164, 14]].map(([x, y, w], i) => (
      <rect key={y} x={x - w / 2} y={y} width={w} height="2" rx="1" fill={BLUSH} className="ff-shimmer" style={{ animationDelay: `${i * .5}s` }} />
    ))}
    <path className="ff-wave" d="M-10 178 q10 -4 20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0" fill="none" stroke={ICE} strokeWidth="1.4" opacity=".4" />
    <path className="ff-wave" style={{ animationDelay: '-3s' }} d="M-10 190 q10 -4 20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0 t20 0" fill="none" stroke={ICE} strokeWidth="1.4" opacity=".28" />
  </svg>
)

const SCENES: { name: string; Art: Art; blink: number; bob: number }[] = [
  { name: 'A sleepy moon', Art: Moon, blink: 6.2, bob: 7.4 },
  { name: 'A little cloud', Art: Cloud, blink: 4.6, bob: 6.2 },
  { name: 'A flower', Art: Flower, blink: 5.4, bob: 8.1 },
  { name: 'Morning coffee', Art: Coffee, blink: 5.9, bob: 6.8 },
  { name: 'A sunset', Art: Sunset, blink: 5.1, bob: 7.7 },
]

const quiet = () => typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

export function LittleFrames({ className }: { className?: string }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, '')
  const field = useRef<HTMLDivElement>(null)
  const [order, setOrder] = useState(() => SCENES.map((_, i) => i))
  const [awake, setAwake] = useState<number | null>(null)
  const [seen, setSeen] = useState(true)
  const nap = useRef<number | undefined>(undefined)
  const wake = (k: number, ms = 2200) => {
    setAwake(k); window.clearTimeout(nap.current)
    nap.current = window.setTimeout(() => setAwake(null), ms)
  }

  // the cursor anywhere on the page leans the field: once a frame, only while it's on screen
  useEffect(() => {
    const el = field.current
    if (!el || !seen || quiet()) return
    let raf = 0, px = 0, py = 0
    const paint = () => {
      raf = 0
      const [x, y] = lean(px, py, el.getBoundingClientRect())
      el.style.setProperty('--mx', x.toFixed(3)); el.style.setProperty('--my', y.toFixed(3))
    }
    const move = (e: PointerEvent) => { px = e.clientX; py = e.clientY; if (!raf) raf = requestAnimationFrame(paint) }
    window.addEventListener('pointermove', move, { passive: true })
    return () => { window.removeEventListener('pointermove', move); if (raf) cancelAnimationFrame(raf) }
  }, [seen])

  // off screen or in a hidden tab, nothing moves
  useEffect(() => {
    const el = field.current
    if (!el || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver(([e]) => setSeen(e.isIntersecting && !document.hidden))
    io.observe(el)
    const vis = () => setSeen(!document.hidden)
    document.addEventListener('visibilitychange', vis)
    return () => { io.disconnect(); document.removeEventListener('visibilitychange', vis) }
  }, [])

  // now and then one of them stirs by itself
  useEffect(() => {
    if (!seen || quiet()) return
    const t = window.setInterval(() => wake(Math.floor(Math.random() * SCENES.length), 1500), 11000)
    return () => window.clearInterval(t)
  }, [seen])
  useEffect(() => () => window.clearTimeout(nap.current), [])

  return (
    <div ref={field} role="group" aria-label="A few small moments" className={`ff-field${seen ? '' : ' ff-still'} ${className ?? ''}`}>
      {SCENES.map((sc, k) => {
        const slot = order.indexOf(k)
        const s = SLOTS[slot]
        const focus = slot === 0
        return (
          <button key={sc.name} type="button" aria-label={focus ? sc.name : `Bring ${sc.name.toLowerCase()} into focus`}
                  className="ff-frame" data-focus={focus} data-awake={awake === k}
                  style={{ '--x': `${s.x}px`, '--y': `${s.y}px`, '--s': s.s, '--d': s.d, '--blink': `${sc.blink}s`, zIndex: s.z } as CSSProperties}
                  onClick={() => { if (!focus) setOrder((o) => bringForward(o, k)); wake(k) }}>
            <span className="ff-par">
              <span className="ff-bob" style={{ animationDuration: `${sc.bob}s`, animationDelay: `${-k * 1.3}s` }}>
                <span className="ff-pic"><sc.Art id={`${id}${k}`} /></span>
                <span className="ff-corners"><Brackets size={18} className="text-zinc-100 [inset:-12px]" /></span>
              </span>
            </span>
          </button>
        )
      })}
    </div>
  )
}
