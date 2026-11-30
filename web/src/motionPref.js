import { createContext, useContext, useEffect, useState } from 'react'

// One switch for all animation on the site. Default: motion ON, unless the visitor turned it off here.
// (A screenshot/print run can force it off with ?motion=off.) The OS "reduce motion" setting is honoured
// only when the visitor hasn't chosen, and the nav button lets anyone flip it either way.
const KEY = 'fpt-motion'

function initial() {
  const forced = new URLSearchParams(window.location.search).get('motion')
  if (forced === 'off' || forced === 'on') return forced === 'on'
  try {
    const saved = localStorage.getItem(KEY)
    if (saved === 'on' || saved === 'off') return saved === 'on'
  } catch { /* private mode */ }
  return true
}

export const MotionContext = createContext({ motionOn: true, setMotionOn: () => {} })

export function useMotionState() {
  const [motionOn, set] = useState(initial)
  useEffect(() => { document.documentElement.dataset.motion = motionOn ? 'on' : 'off' }, [motionOn])
  const setMotionOn = (on) => {
    set(on)
    try { localStorage.setItem(KEY, on ? 'on' : 'off') } catch { /* private mode */ }
  }
  return { motionOn, setMotionOn }
}

// true when animations should be skipped
export function useCalm() {
  return !useContext(MotionContext).motionOn
}
