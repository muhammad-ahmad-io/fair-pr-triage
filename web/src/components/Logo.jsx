import { useId } from 'react'

// Brand mark: a glossy lime tile holding three queue bars of falling length and a protective arc
// (the newcomer-fair threshold). Drawn as SVG so it stays sharp at every size; same art as /favicon.svg.
export default function Logo({ size = 28, glow = true }) {
  const id = useId().replace(/:/g, '')
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden className="shrink-0"
         style={glow ? { filter: 'drop-shadow(0 0 10px rgba(217,238,80,0.45))' } : undefined}>
      <defs>
        <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f6fccf" /><stop offset="0.45" stopColor="#d9ee50" /><stop offset="1" stopColor="#9fb22a" />
        </linearGradient>
        <radialGradient id={`h${id}`} cx="0.35" cy="0.15" r="0.7">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.75" /><stop offset="1" stopColor="#ffffff" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="32" height="32" rx="9" fill={`url(#g${id})`} />
      <rect width="32" height="32" rx="9" fill={`url(#h${id})`} />
      <rect x="0.5" y="0.5" width="31" height="31" rx="8.5" fill="none" stroke="#111113" strokeOpacity="0.22" />
      <g stroke="#111113" strokeLinecap="round" fill="none">
        <path d="M8.5 10.5h15M8.5 16h10.5M8.5 21.5h6" strokeWidth="3" />
        <path d="M20.5 19.5a5 5 0 0 0 5 5" strokeWidth="2.4" />
      </g>
    </svg>
  )
}
