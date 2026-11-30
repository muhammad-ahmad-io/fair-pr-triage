import { useEffect, useRef, useState } from 'react'
import { animate, motion, useInView } from 'motion/react'
import { useCalm } from '../motionPref'

const EASE = [0.22, 1, 0.36, 1]  // the one easing curve (unslop tokens)

// Headline that rises word by word out of a blur.
export function Words({ text, className = '', delay = 0, stagger = 0.07 }) {
  const calm = useCalm()
  const words = text.split(' ')
  return (
    <span className={className} aria-label={text}>
      {words.map((w, i) => (
        <span key={i} className="inline-block overflow-hidden pb-[0.08em] align-bottom" aria-hidden>
          <motion.span className="inline-block" initial={calm ? false : { y: '100%', opacity: 0, filter: 'blur(8px)' }}
                       whileInView={{ y: 0, opacity: 1, filter: 'blur(0px)' }} viewport={{ once: true }}
                       transition={{ delay: delay + i * stagger, duration: 0.8, ease: EASE }}>
            {w}{i < words.length - 1 ? ' ' : ''}
          </motion.span>
        </span>
      ))}
    </span>
  )
}

// Text that "decodes" from random glyphs when it scrolls into view (terminal feel for labels).
const GLYPHS = '!<>-_\\/[]{}=+*^?#0123456789ABCDEF'
export function Scramble({ text, className = '', speed = 28 }) {
  const calm = useCalm()
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-40px' })
  const [out, setOut] = useState(calm ? text : text.replace(/\S/g, '·'))
  useEffect(() => {
    if (calm) { setOut(text); return }
    if (!inView) return
    let frame = 0
    const total = text.length * 2 + 8
    const id = setInterval(() => {
      frame++
      const done = Math.floor((frame / total) * text.length)
      setOut(text.split('').map((c, i) => (c === ' ' || i < done ? c : GLYPHS[(Math.random() * GLYPHS.length) | 0])).join(''))
      if (frame >= total) { clearInterval(id); setOut(text) }
    }, speed)
    return () => clearInterval(id)
  }, [inView, text, calm, speed])
  return <span ref={ref} className={className} aria-label={text}>{out}</span>
}

// Hand-drawn underline that draws itself under an accent word.
export function Underline({ className = '', delay = 0.9 }) {
  const calm = useCalm()
  return (
    <svg viewBox="0 0 300 24" preserveAspectRatio="none" className={className} aria-hidden>
      <motion.path d="M4 16 C 60 6, 120 4, 170 10 S 260 20, 296 8" fill="none" stroke="var(--accent)" strokeWidth="4" strokeLinecap="round"
                   initial={calm ? false : { pathLength: 0 }} whileInView={{ pathLength: 1 }} viewport={{ once: true }}
                   transition={{ delay, duration: 1.1, ease: EASE }} />
    </svg>
  )
}

// A 10x10 grid of dots; `lit` of them light up in `color` (each dot = 1 in 100).
export function DotGrid({ lit, color = 'var(--raise)', label }) {
  const calm = useCalm()
  return (
    <div role="img" aria-label={label}>
      <div className="grid grid-cols-10 gap-[5px]">
        {Array.from({ length: 100 }, (_, i) => {
          const on = i < lit
          return (
            <motion.span key={i} className="aspect-square rounded-full"
                         animate={{ backgroundColor: on ? color : 'var(--surface-3)', scale: on ? 1 : 0.72 }}
                         transition={calm ? { duration: 0 } : { delay: (on ? i : 100 - i) * 0.006, type: 'spring', stiffness: 300, damping: 20 }} />
          )
        })}
      </div>
    </div>
  )
}

// Ring that fills to `value` (0-1) with a tick at `baseline`.
export function Ring({ value, baseline, size = 64 }) {
  const calm = useCalm()
  const r = size / 2 - 5, c = 2 * Math.PI * r
  const ref = useRef(null)
  const inView = useInView(ref, { once: true })
  const a = (baseline * 360 - 90) * (Math.PI / 180)
  return (
    <svg ref={ref} width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--surface-3)" strokeWidth="6" />
      <motion.circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--accent)" strokeWidth="6" strokeLinecap="round"
                     transform={`rotate(-90 ${size / 2} ${size / 2})`} strokeDasharray={c}
                     initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: inView || calm ? c * (1 - value) : c }}
                     transition={{ duration: calm ? 0 : 1.6, ease: EASE }} />
      <line x1={size / 2 + (r - 6) * Math.cos(a)} y1={size / 2 + (r - 6) * Math.sin(a)} x2={size / 2 + (r + 6) * Math.cos(a)} y2={size / 2 + (r + 6) * Math.sin(a)}
            stroke="var(--ink-3)" strokeWidth="2" />
    </svg>
  )
}

// Horizontal bar that grows (or shrinks) to `value` when in view.
export function GrowBar({ value, from = 0, color = 'var(--accent)', height = 8 }) {
  const calm = useCalm()
  const ref = useRef(null)
  const inView = useInView(ref, { once: true })
  return (
    <div ref={ref} className="w-full rounded-full bg-surface3" style={{ height }}>
      <motion.div className="h-full rounded-full" style={{ background: color, boxShadow: `0 0 18px -4px ${color}` }}
                  initial={{ width: `${from * 100}%` }} animate={{ width: `${(inView || calm ? value : from) * 100}%` }}
                  transition={{ duration: calm ? 0 : 1.4, delay: 0.2, ease: EASE }} />
    </div>
  )
}

// Live triage feed: real results the model produced for real PRs, typed out like a terminal log.
const FEED = [
  { pr: 'juliasymbolics/symbolicutils.jl#1122', risk: 79, band: 'normal', note: 'first-timer · kept in queue by fair threshold' },
  { pr: 'openai/openai-agents-js#1785', risk: 69, band: 'review later', note: 'closed on GitHub' },
  { pr: 'openai/openai-agents-js#1985', risk: 21, band: 'likely to land', note: 'AI agent (Codex) · merged' },
  { pr: '78/xiaozhi-esp32#2438', risk: 99, band: 'review later', note: 'opened as draft' },
  { pr: '78/xiaozhi-esp32#2380', risk: 87, band: 'normal', note: 'first-timer · kept in queue by fair threshold' },
  { pr: '78/xiaozhi-esp32#2365', risk: 43, band: 'likely to land', note: 'returning contributor' },
]
const BAND_COLOR = { 'review later': 'var(--raise)', normal: 'var(--ink-2)', 'likely to land': 'var(--good)' }

export function TriageFeed() {
  const calm = useCalm()
  const [n, setN] = useState(calm ? FEED.length : 1)
  useEffect(() => {
    if (calm) return
    const id = setInterval(() => setN((k) => k + 1), 2300)
    return () => clearInterval(id)
  }, [calm])
  const rows = Array.from({ length: Math.min(n, 4) }, (_, i) => FEED[(n - 1 - i + FEED.length * 10) % FEED.length]).reverse()
  return (
    <div className="glass overflow-hidden rounded-xl font-mono text-[12px] leading-relaxed">
      <div className="flex items-center gap-2 border-b border-line px-3 py-2 text-ink3">
        <span className="h-2 w-2 rounded-full bg-good" /> fair-pr-triage · live feed
      </div>
      <div className="space-y-1 px-3 py-2.5">
        {rows.map((r, i) => (
          <motion.div key={`${n}-${i}-${r.pr}`} initial={calm || i < rows.length - 1 ? false : { opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }}
                      className="flex flex-wrap items-baseline gap-x-2">
            <span className="text-ink3">›</span>
            <span className="text-ink">{r.pr}</span>
            <span className="tabular" style={{ color: BAND_COLOR[r.band] }}>{String(r.risk).padStart(2, ' ')}%</span>
            <span style={{ color: BAND_COLOR[r.band] }}>{r.band}</span>
            <span className="text-ink3">— {r.note}</span>
          </motion.div>
        ))}
        <div className="caret text-ink3">›</div>
      </div>
    </div>
  )
}

// Animated count used by stat tiles.
export function Count({ to, decimals = 0, suffix = '' }) {
  const calm = useCalm()
  const ref = useRef(null)
  const inView = useInView(ref, { once: true })
  const [v, setV] = useState(calm ? to : 0)
  useEffect(() => {
    if (calm || !inView) return
    const c = animate(0, to, { duration: 1.5, ease: EASE, onUpdate: setV })
    return () => c.stop()
  }, [inView, to, calm])
  return <span ref={ref} className="tabular">{v.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}{suffix}</span>
}

// Card with a light that travels around its border (a rotating conic gradient behind a 1px gap).
export function GlowBorder({ children, className = '', inner = '' }) {
  const calm = useCalm()
  return (
    <div className={`relative overflow-hidden rounded-2xl p-px ${className}`}>
      <div className="absolute inset-0 rounded-2xl bg-[var(--line-strong)]" />
      {!calm && (
        <motion.div className="absolute left-1/2 top-1/2 aspect-square w-[250%] -translate-x-1/2 -translate-y-1/2"
                    style={{ background: 'conic-gradient(from 0deg, transparent 0deg, transparent 220deg, rgba(217,238,80,0.15) 260deg, #d9ee50 330deg, #f4fbc9 350deg, transparent 360deg)' }}
                    animate={{ rotate: 360 }} transition={{ duration: 6, repeat: Infinity, ease: 'linear' }} />
      )}
      <div className={`relative rounded-[15px] bg-surface ${inner}`}>{children}</div>
      {!calm && <div className="pointer-events-none absolute -inset-px -z-10 rounded-2xl opacity-60 blur-2xl" style={{ background: 'radial-gradient(closest-side, rgba(217,238,80,.18), transparent)' }} />}
    </div>
  )
}

// Page title used across the app: one wide, heavy line; no eyebrow label, no accent word.
export function PageTitle({ title, accent, center = false }) {
  return (
    <motion.h1 initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, ease: EASE }}
               className={`font-display text-[32px] font-medium leading-[1.15] tracking-[-0.01em] text-ink sm:text-[36px] ${center ? 'text-center' : ''}`}>
      {title}{accent && <> <span className="text-aurora">{accent}</span></>}
    </motion.h1>
  )
}

// The hero headline, written as a code diff: the old habit is deleted, the new rule is added.
export function DiffHeadline({ removed, added }) {
  const calm = useCalm()
  const [typed, setTyped] = useState(calm ? added.length : 0)
  const [struck, setStruck] = useState(calm)
  useEffect(() => {
    if (calm) return
    const t1 = setTimeout(() => setStruck(true), 700)
    let id
    const t2 = setTimeout(() => {
      id = setInterval(() => setTyped((n) => { if (n >= added.length) { clearInterval(id); return n } return n + 1 }), 42)
    }, 1500)
    return () => { clearTimeout(t1); clearTimeout(t2); clearInterval(id) }
  }, [calm, added])
  const row = 'grid grid-cols-[32px_1fr] items-start rounded-lg px-2 py-1 sm:grid-cols-[48px_1fr]'
  return (
    <div className="font-display font-medium leading-[1.05] tracking-[-0.03em]" aria-label={added}>
      <motion.div initial={calm ? false : { opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.5 }}
                  className={`${row} text-[clamp(18px,2.2vw,28px)] tracking-[-0.01em] text-ink3`} style={{ background: 'linear-gradient(90deg, rgba(255,101,104,0.10), transparent 85%)', boxShadow: 'inset 2px 0 0 var(--raise)' }} aria-hidden>
        <span className="font-mono text-[var(--critical)]">−</span>
        <span className="relative w-fit sm:whitespace-nowrap">
          {removed}
          <motion.span className="absolute left-0 top-1/2 h-0.5 -translate-y-1/2 rounded-full bg-[var(--critical)]"
                       initial={{ width: calm ? '100%' : 0 }} animate={{ width: struck ? '100%' : 0 }} transition={{ duration: 0.6, ease: EASE }} />
        </span>
      </motion.div>
      <div className={`${row} mt-2 text-[clamp(40px,6vw,72px)] text-ink`} style={{ background: 'linear-gradient(90deg, rgba(217,238,80,0.09), transparent 85%)', boxShadow: 'inset 2px 0 0 var(--lime)' }} aria-hidden>
        <span className="pt-[0.14em] font-mono text-[0.45em] text-[var(--good)]">+</span>
        <span className="text-aurora pb-[0.08em]">
          {added.slice(0, typed)}
          {typed < added.length && <span className="inline-block w-[0.05em] translate-y-[0.1em] bg-[var(--lime)]" style={{ height: '0.85em' }} />}
        </span>
      </div>
    </div>
  )
}

// Results written as a diff, with a line-number gutter like a GitHub file view.
export function DiffBlock({ title, lines }) {
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface">
      <div className="flex items-center gap-2 border-b border-line bg-surface2 px-4 py-2.5 font-mono text-[13px] text-ink2">
        {title}
      </div>
      <div className="overflow-x-auto font-mono text-[13px] leading-7">
        {lines.map(([sign, text, note], i) => (
          <motion.div key={i} className="grid grid-cols-[3rem_1.5rem_1fr] sm:grid-cols-[3.5rem_1.75rem_1fr]"
               initial={{ opacity: 0, x: -10 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true, margin: '-40px' }}
               transition={{ delay: 0.2 + i * 0.12, duration: 0.4, ease: EASE }}
               style={{ background: sign === '+' ? 'var(--diff-add)' : sign === '-' ? 'var(--diff-del)' : sign === '@' ? 'var(--surface-2)' : undefined }}>
            <span className="select-none pr-3 text-right text-ink3">{sign === '@' ? '…' : i}</span>
            <span className="select-none" style={{ color: sign === '+' ? 'var(--good)' : sign === '-' ? 'var(--critical)' : 'var(--ink-3)' }}>{sign === '@' ? '' : sign}</span>
            <span className={`whitespace-pre pr-4 ${sign === '@' ? 'text-ink3' : 'text-ink'}`}>
              {text}{note && <span className="text-ink3">  {note}</span>}
            </span>
          </motion.div>
        ))}
      </div>
    </div>
  )
}

// GitHub-contribution-style grid: 100 squares = 100 good (merged) PRs. Green = kept in the queue; red = pushed back.
export function ContribGrid({ pushed, label }) {
  const calm = useCalm()
  return (
    <div role="img" aria-label={label} className="grid grid-cols-10 gap-1" style={{ perspective: 600 }}>
      {Array.from({ length: 100 }, (_, i) => {
        const level = [0.6, 0.75, 0.88, 1][(i * 7 + (i % 3) * 5) % 4]
        const red = i < pushed
        return (
          <motion.span key={i} className="aspect-square rounded-[4px]"
                       style={{ background: red ? 'var(--bar-raise)' : `color-mix(in srgb, var(--go) ${Math.round(level * 100)}%, var(--surface-2))`, boxShadow: red ? 'var(--glow-raise)' : 'none',
                                transition: calm ? 'none' : `background-color 300ms var(--ease) ${(red ? i : 100 - i) * 4}ms` }}
                       animate={{ rotateY: red ? 180 : 0 }}
                       transition={calm ? { duration: 0 } : { delay: (red ? i : 100 - i) * 0.004, duration: 0.3, ease: EASE }} />
        )
      })}
    </div>
  )
}
