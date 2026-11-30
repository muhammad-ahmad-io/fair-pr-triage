import { motion } from 'motion/react'

// Diverging bars: the model's per-signal contribution to the log-odds of "not merged".
// Polarity uses the diverging pair (raise = red, lower = blue) and is always also written out as text.
export default function ReasonBars({ reasons }) {
  const max = Math.max(...reasons.map((r) => Math.abs(r.effect)), 1e-9)
  return (
    <ul className="space-y-4">
      {reasons.map((r, i) => {
        const up = r.effect > 0
        return (
          <li key={r.raw} title={`${r.feature} — ${r.direction} (log-odds ${up ? '+' : ''}${r.effect.toFixed(2)})`}>
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="text-ink">{r.feature}</span>
              <span className="shrink-0 text-[13px] text-ink3"><span style={{ color: up ? 'var(--raise)' : 'var(--lower)' }}>{up ? '▲' : '▼'}</span> {r.direction}</span>
            </div>
            <div className="relative mt-2 h-2 rounded-full bg-surface3">
              <div className="absolute inset-y-0 left-1/2 w-px bg-linestrong" />
              <motion.div initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ delay: 0.2 + Math.min(i, 5) * 0.05, duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
                          className={`absolute inset-y-0 rounded-full ${up ? 'left-1/2 origin-left' : 'right-1/2 origin-right'}`}
                          style={{ width: `${(Math.abs(r.effect) / max) * 50}%`, background: up ? 'var(--bar-raise)' : 'var(--bar-lower)', boxShadow: up ? 'var(--glow-raise)' : 'var(--glow-lower)' }} />
            </div>
          </li>
        )
      })}
      <li className="flex justify-between pt-1 text-xs text-ink3"><span>Lowers the risk</span><span>Raises the risk</span></li>
    </ul>
  )
}
