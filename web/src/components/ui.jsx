import { useEffect, useRef, useState } from 'react'
import { animate, motion, useInView, useMotionValue, useSpring } from 'motion/react'
import { useCalm } from '../motionPref'
import { AlertTriangle, ArrowRight, ArrowUpRight, CheckCircle2, Clock, Loader2, MinusCircle } from 'lucide-react'
import { pct } from '../api'

export function Card({ title, subtitle, children, className = '', right, icon: Icon }) {
  return (
    <section className={`glass rounded-xl p-5 sm:p-6 ${className}`}>
      {(title || right) && (
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            {Icon && <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-surface2 text-ink2"><Icon size={16} /></span>}
            <div>
              {title && <h2 className="text-base font-medium text-ink">{title}</h2>}
              {subtitle && <p className="mt-0.5 text-sm text-ink3">{subtitle}</p>}
            </div>
          </div>
          {right}
        </div>
      )}
      {children}
    </section>
  )
}

const BANDS = {
  'review later': { icon: Clock, dot: 'bg-raise', label: 'Review later' },
  normal: { icon: MinusCircle, dot: 'bg-ink3', label: 'Normal queue' },
  'likely to land': { icon: CheckCircle2, dot: 'bg-go', label: 'Likely to land' },
}

// Status always ships with an icon and a label, never colour alone.
export function BandChip({ band, size = 'md' }) {
  const b = BANDS[band] || BANDS.normal
  const Icon = b.icon
  return (
    <span className={`inline-flex items-center gap-2 rounded-md border border-line bg-surface2 ${size === 'sm' ? 'h-6 px-2 text-xs' : 'mt-3 h-7 px-3 text-sm'} font-medium text-ink`}>
      <span className={`h-2 w-2 rounded-full ${b.dot}`} aria-hidden />
      {b.label}
    </span>
  )
}

export function Badge({ children, tone = 'plain' }) {
  const tones = { plain: 'border-line text-ink2 bg-surface2', brand: 'border-transparent text-accent bg-accentsoft' }
  return <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>
}

export function Spinner({ label }) {
  return (
    <div className="flex items-center gap-2 text-sm text-ink2" role="status">
      <Loader2 size={16} className="animate-spin" aria-hidden /> {label}
    </div>
  )
}

export function Skeleton({ className = '' }) {
  return <div className={`shimmer rounded-xl ${className}`} aria-hidden />
}

export function ErrorBox({ error }) {
  if (!error) return null
  return (
    <div className="glass flex items-start gap-2 rounded-xl p-3 text-sm text-ink" role="alert">
      <AlertTriangle size={16} className="mt-0.5 shrink-0 text-critical" aria-hidden />
      <span>{String(error.message || error)}</span>
    </div>
  )
}

// Buttons: a lime pill with a round arrow "knob". Hover: the button leans toward the cursor (magnetic),
// the knob floods the pill with ink, the label rolls up to a lime copy and the arrow turns from NE to E.
// The secondary button is an outline pill with the same label roll. Works as <button> or, with href, as <a>.
function Roll({ children }) {
  return (
    <span className="btn-roll">
      <span>{children}</span>
      <span aria-hidden>{children}</span>
    </span>
  )
}

export function Button({ children, variant = 'primary', size = 'md', href, className = '', ...props }) {
  const calm = useCalm()
  const ref = useRef(null)
  const x = useMotionValue(0), y = useMotionValue(0)
  const sx = useSpring(x, { stiffness: 260, damping: 18, mass: 0.4 }), sy = useSpring(y, { stiffness: 260, damping: 18, mass: 0.4 })
  const onMove = (e) => {
    if (calm || props.disabled) return
    const b = ref.current.getBoundingClientRect()
    x.set((e.clientX - b.left - b.width / 2) * 0.22); y.set((e.clientY - b.top - b.height / 2) * 0.35)
  }
  const reset = () => { x.set(0); y.set(0) }
  const Tag = href ? motion.a : motion.button
  const primary = variant === 'primary'
  return (
    <Tag ref={ref} href={href} {...props} onMouseMove={onMove} onMouseLeave={reset} style={{ x: sx, y: sy }} whileTap={{ scale: 0.96 }}
         className={`${primary ? 'btn-knob' : 'btn-ghost'} ${size === 'sm' ? 'btn-sm' : ''} group ${className}`}>
      {primary && <span className="btn-flood" aria-hidden />}
      <Roll>{children}</Roll>
      {primary
        ? <span className="btn-knob-dot" aria-hidden><ArrowUpRight size={size === 'sm' ? 15 : 18} strokeWidth={2} className="btn-arrow" /></span>
        : <ArrowRight size={16} strokeWidth={2} className="btn-ghost-arrow" aria-hidden />}
    </Tag>
  )
}

// Animated number that counts up when scrolled into view.
export function CountUp({ value, decimals = 0, suffix = '', prefix = '', duration = 1.4 }) {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-40px' })
  const reduce = useCalm()
  const [shown, setShown] = useState(reduce ? value : 0)
  useEffect(() => {
    if (!inView || reduce) return
    const c = animate(0, value, { duration, ease: [0.16, 1, 0.3, 1], onUpdate: setShown })
    return () => c.stop()
  }, [inView, value, duration, reduce])
  return <span ref={ref} className="tabular">{prefix}{shown.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}{suffix}</span>
}

// Fade-and-rise when a block scrolls into view.
export function Reveal({ children, delay = 0, className = '', y = 24 }) {
  const calm = useCalm()
  return (
    <motion.div className={className} initial={calm ? false : { opacity: 0, y }} whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, margin: '-60px' }} transition={{ duration: 0.7, delay, ease: [0.16, 1, 0.3, 1] }}>
      {children}
    </motion.div>
  )
}

export function Stat({ label, value, note }) {
  return (
    <div className="glass rounded-xl p-5">
      <div className="text-sm text-ink3">{label}</div>
      <div className="tabular mt-2 text-[30px] font-medium leading-none text-ink">{value}</div>
      {note && <div className="mt-1 text-xs text-ink3">{note}</div>}
    </div>
  )
}

// Radial risk gauge: 240° arc, fill = risk, ticks = the thresholds that decide the band.
export function RiskGauge({ risk, ticks = [], size = 220 }) {
  const reduce = useCalm()
  const r = size / 2 - 16, cx = size / 2, cy = size / 2
  const start = 150, sweep = 240
  const pt = (f, rr = r) => {
    const a = ((start + sweep * f) * Math.PI) / 180
    return [cx + rr * Math.cos(a), cy + rr * Math.sin(a)]
  }
  const arc = (f) => {
    const [x0, y0] = pt(0), [x1, y1] = pt(f)
    return `M ${x0} ${y0} A ${r} ${r} 0 ${sweep * f > 180 ? 1 : 0} 1 ${x1} ${y1}`
  }
  const [shown, setShown] = useState(reduce ? risk : 0)
  useEffect(() => {
    if (reduce) { setShown(risk); return }
    const c = animate(0, risk, { duration: 1.3, ease: [0.16, 1, 0.3, 1], onUpdate: setShown })
    return () => c.stop()
  }, [risk, reduce])
  return (
    <div className="relative" style={{ width: size, height: size * 0.86 }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-label={`Risk ${pct(risk)}`} role="img">
        <path d={arc(1)} stroke="var(--surface-3)" strokeWidth="14" fill="none" strokeLinecap="round" />
        <defs>
          <linearGradient id="gauge-hot" x1="0" y1="1" x2="1" y2="0">
            <stop offset="0" style={{ stopColor: '#ff8fa3' }} /><stop offset="0.6" style={{ stopColor: 'var(--raise)' }} /><stop offset="1" style={{ stopColor: '#ff1744' }} />
          </linearGradient>
        </defs>
        {shown > 0.005 && <path d={arc(Math.min(shown, 0.999))} stroke="url(#gauge-hot)" strokeWidth="14" fill="none" strokeLinecap="round" style={{ filter: 'drop-shadow(0 0 8px rgba(255,45,85,0.7))' }} />}
        {ticks.map((t) => {
          const [x0, y0] = pt(t.value, r - 13), [x1, y1] = pt(t.value, r + 13)
          return <line key={t.label} x1={x0} y1={y0} x2={x1} y2={y1} stroke="var(--ink)" strokeWidth={t.strong ? 2.5 : 1.5} strokeOpacity={t.strong ? 1 : 0.5} />
        })}
      </svg>
      <div className="absolute inset-x-0 top-[34%] text-center">
        <div className="tabular text-5xl font-medium text-ink">{Math.round(shown * 100)}%</div>
        <div className="mx-auto mt-1 max-w-[150px] text-xs leading-snug text-ink3">chance of not being merged within 30 days</div>
      </div>
    </div>
  )
}

export function SectionHeading({ eyebrow, title, children }) {
  return (
    <Reveal className="mx-auto max-w-2xl text-center">
      {eyebrow && <div className="mono-label text-[var(--accent)]">{eyebrow}</div>}
      <h2 className="mt-3 font-display text-[32px] font-medium leading-[1.15] tracking-[-0.01em] text-ink sm:text-[36px]">{title}</h2>
      {children && <p className="mt-4 text-ink2">{children}</p>}
    </Reveal>
  )
}
