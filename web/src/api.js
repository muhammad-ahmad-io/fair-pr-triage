// Thin wrappers over the FastAPI endpoints; errors carry the server's message.
//
// Builds:
// - default (served by FastAPI): calls /api/... on the same host.
// - VITE_API_BASE=https://... : calls a FastAPI server on another host (e.g. the Render service).
// - VITE_STATIC=1 with no API base: a static demo (Firebase Hosting) that reads saved example results from /data/.
const BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')
const STATIC = import.meta.env.VITE_STATIC === '1' && !BASE

async function call(path, options) {
  const r = await fetch(BASE + path, options)
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(body.detail || `Request failed (${r.status})`)
  return body
}

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
const prKey = (url) => {
  const m = /github\.com\/([^/]+\/[^/]+)\/pull\/(\d+)/i.exec(url || '')
  return m ? slug(`${m[1]}-${m[2]}`) : null
}
const LIVE_ONLY = 'This demo site shows saved results for the example pull requests and repositories. ' +
  'Live analysis of any other link runs on the self-hosted server: pip install it from GitHub and run ' +
  '"uvicorn fair_pr_triage.app.server:app".'

async function saved(file) {
  const r = await fetch(`/data/${file}`)
  if (!r.ok) throw new Error(LIVE_ONLY)
  return r.json()
}

const staticApi = {
  health: () => saved('health.json'),
  insights: () => saved('insights.json'),
  analyze: (url) => (prKey(url) ? saved(`analyze-${prKey(url)}.json`) : Promise.reject(new Error(LIVE_ONLY))),
  explain: (url) => (prKey(url) ? saved(`explain-${prKey(url)}.json`) : Promise.reject(new Error(LIVE_ONLY))),
  queue: (repo) => saved(`queue-${slug(repo.replace(/^https?:\/\/github\.com\//i, ''))}.json`),
  ask: async (question) => {
    const all = await saved('ask.json')
    const hit = all[question.trim().toLowerCase()]
    if (!hit) throw new Error('This demo site answers the example questions. Other questions are answered by the self-hosted server.')
    return hit
  },
}

const liveApi = {
  health: () => call('/api/health'),
  analyze: (url) => call(`/api/analyze?url=${encodeURIComponent(url)}`),
  explain: (url) => call(`/api/explain?url=${encodeURIComponent(url)}`),
  queue: (repo) => call(`/api/queue?repo=${encodeURIComponent(repo)}`),
  insights: () => call('/api/insights'),
  ask: (question) => call('/api/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }) }),
}

// Static site with a remote server (VITE_STATIC=1 + VITE_API_BASE): saved examples answer instantly,
// anything else goes to the server, which may need up to a minute to wake on a free host.
const HYBRID = import.meta.env.VITE_STATIC === '1' && !!BASE
const savedOr = (fromSaved, fromLive) => (...args) => fromSaved(...args).catch(() => fromLive(...args))
const hybridApi = {
  health: () => {
    fetch(BASE + '/api/health').catch(() => {})
    return saved('health.json').catch(() => liveApi.health())
  },
  insights: savedOr(staticApi.insights, liveApi.insights),
  analyze: savedOr(staticApi.analyze, liveApi.analyze),
  explain: savedOr(staticApi.explain, liveApi.explain),
  queue: savedOr(staticApi.queue, liveApi.queue),
  ask: savedOr(staticApi.ask, liveApi.ask),
}

export const api = STATIC ? staticApi : HYBRID ? hybridApi : liveApi

export const pct = (x, digits = 0) => `${(x * 100).toFixed(digits)}%`
