import { useEffect, useState } from 'react'
import { LayoutGroup, motion } from 'motion/react'
import { Bot, ShieldCheck, ShieldOff, UserPlus } from 'lucide-react'
import { api, pct } from '../api'
import { PageTitle } from '../components/anim'
import { go } from '../App'
import { BandChip, Button, ErrorBox, Skeleton, Stat } from '../components/ui'

const EXAMPLES = ['78/xiaozhi-esp32', 'juliasymbolics/symbolicutils.jl', 'openai/openai-agents-js']
const LANES = [
  ['review later', 'Highest risk: look at these last'],
  ['normal', 'Review in the usual order'],
  ['likely to land', 'Lowest risk'],
]

function PRCard({ i, fair }) {
  const changed = i.band !== i.band_single_threshold
  return (
    <motion.button layout layoutId={`pr-${i.number}`} transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
                   onClick={() => go('analyze', { url: i.url })}
                   className={`block w-full rounded-lg border border-line bg-surface p-4 text-left transition-colors duration-150 hover:bg-surface2 ${changed ? 'ring-1 ring-[var(--accent)]' : ''}`}>
      <div className="flex items-start justify-between gap-2">
        <span className="tabular text-lg font-medium text-ink">{pct(i.risk)}</span>
        {i.newcomer && <span className="inline-flex items-center gap-1 rounded-md bg-surface2 px-1.5 py-0.5 text-xs text-ink2"><UserPlus size={12} strokeWidth={1.5} /> first-timer</span>}
        {!i.newcomer && i.agent !== 'human' && <span className="inline-flex items-center gap-1 rounded-md bg-surface2 px-1.5 py-0.5 text-xs text-ink2"><Bot size={12} strokeWidth={1.5} /> {i.agent}</span>}
      </div>
      <div className="mt-1 line-clamp-2 text-sm text-ink">#{i.number} {i.title}</div>
      <div className="mt-1 text-xs text-ink3">{i.author}{i.is_draft ? ' · draft' : ''}</div>
      <div className="mt-2 text-xs text-ink3">{i.top_reason}{i.top_reason_direction ? ` (${i.top_reason_direction})` : ''}</div>
      {changed && <div className="mt-2 text-xs font-medium text-[var(--accent)]">{fair ? 'Kept in the queue by the fair threshold' : 'Pushed back: no fairness fix'}</div>}
    </motion.button>
  )
}

export default function Queue({ params }) {
  const [input, setInput] = useState(params.repo || '')
  const [state, setState] = useState({})
  const [fair, setFair] = useState(true)
  const repo = params.repo

  useEffect(() => {
    if (!repo) { setState({}); return }
    let live = true
    setInput(repo)
    setState({ loading: true })
    api.queue(repo).then((d) => live && setState({ data: d })).catch((e) => live && setState({ error: e }))
    return () => { live = false }
  }, [repo])

  const d = state.data
  const items = d ? d.items.map((i) => ({ ...i, shown: fair ? i.band : i.band_single_threshold })) : []
  const later = items.filter((i) => i.shown === 'review later').length

  return (
    <div className="space-y-6">
      <div className="relative isolate">
        <img src="/media/river.webp" srcSet="/media/river-900.webp 900w, /media/river.webp 1600w" sizes="60vw" alt="" aria-hidden
             className="dark-only pointer-events-none absolute -right-40 -top-28 -z-10 hidden w-[680px] max-w-none opacity-60 md:block"
             style={{ maskImage: 'radial-gradient(ellipse at center, black 35%, transparent 72%)', WebkitMaskImage: 'radial-gradient(ellipse at center, black 35%, transparent 72%)' }} />
        <PageTitle title="Rank a repository's" accent="open pull requests" />
        <p className="mt-4 max-w-2xl text-ink2">
          Only pull requests from outside contributors are scored. Switch the newcomer-fair threshold off and watch which first
          contributions a plain model would push to the back.
        </p>
      </div>
      <form onSubmit={(e) => { e.preventDefault(); if (input.trim()) go('queue', { repo: input.trim() }) }} className="flex flex-col gap-2 rounded-xl border border-linestrong bg-surface p-2 sm:flex-row">
        <label className="sr-only" htmlFor="repo">Repository</label>
        <input id="repo" value={input} onChange={(e) => setInput(e.target.value)} placeholder="owner/repo"
               className="h-11 flex-1 bg-transparent px-3 text-[15px] text-ink outline-none placeholder:text-ink3" />
        <Button type="submit" disabled={state.loading}>Rank open pull requests</Button>
      </form>
      {!repo && (
        <div className="flex flex-wrap gap-2 text-sm">
          {EXAMPLES.map((r) => <button key={r} onClick={() => go('queue', { repo: r })} className="rounded-lg border border-line px-3 py-2 text-ink2 transition-colors duration-150 hover:border-linestrong hover:text-ink">{r}</button>)}
        </div>
      )}
      {state.loading && (
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-4">{[0, 1, 2, 3].map((k) => <Skeleton key={k} className="h-24" />)}</div>
          <div className="grid gap-4 md:grid-cols-3">{[0, 1, 2].map((k) => <Skeleton key={k} className="h-80" />)}</div>
          <p className="text-sm text-ink3">Reading the open PRs and the project's history from GitHub. This usually takes 20–30 seconds.</p>
        </div>
      )}
      <ErrorBox error={state.error} />

      {d && (
        <>
          <div className="grid gap-4 sm:grid-cols-4">
            <Stat label="Outside PRs scored" value={items.length} note={d.skipped.length ? `${d.skipped.length} by maintainers or bots not scored` : undefined} />
            <Stat label="First-time contributors" value={items.filter((i) => i.newcomer).length} />
            <Stat label="In &quot;review later&quot; now" value={later} note={fair ? 'with the fair threshold' : 'with one threshold'} />
            <Stat label="First-timers protected" value={d.protected_newcomers} note="pushed back without the fair threshold" />
          </div>

          <div className="glass flex flex-wrap items-center justify-between gap-4 rounded-xl p-4">
            <div>
              <div className="font-medium text-ink">{d.repo}</div>
              <div className="text-sm text-ink3">Cards are ordered by risk inside each lane. Click one for the full analysis</div>
            </div>
            <button onClick={() => setFair(!fair)} role="switch" aria-checked={fair}
                    className="inline-flex h-10 items-center gap-3 rounded-lg border border-linestrong bg-surface2 px-4 text-sm font-medium text-ink">
              {fair ? <ShieldCheck size={16} strokeWidth={1.5} className="text-ink3" /> : <ShieldOff size={16} strokeWidth={1.5} className="text-ink3" />}
              <span className={`relative h-5 w-9 rounded-full transition-colors duration-150 ${fair ? 'bg-[var(--accent)]' : 'bg-surface3'}`}>
                <span className="absolute left-0 top-0.5 h-4 w-4 rounded-full bg-white transition-transform duration-150" style={{ transform: `translateX(${fair ? 18 : 2}px)` }} />
              </span>
              Newcomer-fair threshold: {fair ? 'on' : 'off'}
            </button>
          </div>

          {items.length === 0 && <p className="text-sm text-ink2">No open pull requests from outside contributors right now.</p>}
          <LayoutGroup>
            <div className="grid gap-4 md:grid-cols-3">
              {LANES.map(([band, note]) => {
                const lane = items.filter((i) => i.shown === band)
                return (
                  <section key={band} className="rounded-xl border border-line bg-bg2 p-3">
                    <div className="mb-2 flex items-center justify-between px-1">
                      <BandChip band={band} size="sm" />
                      <span className="text-xs text-ink3 tabular">{lane.length}</span>
                    </div>
                    <p className="mb-3 px-1 text-xs text-ink3">{note}</p>
                    <div className="space-y-2">{lane.map((i) => <PRCard key={i.number} i={i} fair={fair} />)}</div>
                  </section>
                )
              })}
            </div>
          </LayoutGroup>
          {d.skipped.length > 0 && (
            <details className="text-sm text-ink3">
              <summary className="cursor-pointer hover:text-ink2">Not scored: {d.skipped.length} PRs by maintainers or bots</summary>
              <ul className="mt-2 space-y-1">{d.skipped.map((s) => <li key={s.number}><a className="hover:text-ink" href={s.url} target="_blank" rel="noreferrer">#{s.number} {s.title}</a> · {s.author}</li>)}</ul>
            </details>
          )}
        </>
      )}
    </div>
  )
}
