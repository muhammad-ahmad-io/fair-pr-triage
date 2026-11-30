import { useEffect, useState } from 'react'

const NAMES = ['chart-surface', 'surface-2', 'line', 'ink', 'ink-2', 'ink-3', 'accent', 's2', 's3', 's4', 'raise', 'lower']

function read() {
  const cs = getComputedStyle(document.documentElement)
  return Object.fromEntries(NAMES.map((n) => [n, cs.getPropertyValue(`--${n}`).trim()]))
}

// SVG presentation attributes can't take var(), so charts read the resolved token values and re-read on theme change.
export function useTokens() {
  const [tokens, setTokens] = useState(read)
  useEffect(() => {
    const mo = new MutationObserver(() => setTokens(read()))
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => mo.disconnect()
  }, [])
  return tokens
}

// Dark is the default look; light is opt-in and remembered per browser.
export function getStoredTheme() {
  const forced = new URLSearchParams(window.location.search).get('theme')  // e.g. ?theme=light for screenshots
  if (forced === 'light' || forced === 'dark') return forced
  try { return localStorage.getItem('fpt-theme') === 'light' ? 'light' : 'dark' } catch { return 'dark' }
}

export function applyTheme(theme) {
  if (theme === 'light') document.documentElement.setAttribute('data-theme', 'light')
  else document.documentElement.removeAttribute('data-theme')
  try { localStorage.setItem('fpt-theme', theme) } catch { /* private mode */ }
}
