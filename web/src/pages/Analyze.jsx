import { useEffect, useState } from 'react'
import { motion } from 'motion/react'
import { ArrowRight, Bot, ExternalLink, Filter, GitPullRequest, History, Info, Search, ShieldCheck, BrainCircuit, UserPlus, Users, Wand2, Waypoints } from 'lucide-react'
import { api, pct } from '../api'
import { PageTitle } from '../components/anim'
import { go } from '../App'
import { Badge, BandChip, Button, Card, ErrorBox, RiskGauge, Skeleton } from '../components/ui'
import ReasonBars from '../components/ReasonBars'

const EXAMPLES = [
  ['A merged first contribution', 'https://github.com/juliasymbolics/symbolicutils.jl/pull/1122'],
  ['A returning contributor, closed', 'https://github.com/openai/openai-agents-js/pull/1785'],
  ['An AI-agent PR, merged', 'https://github.com/openai/openai-agents-js/pull/1985'],
]

const rise = (i = 0) => ({ initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, transition: { delay: i * 0.05, duration: 0.35, ease: [0.22, 1, 0.36, 1] } })

function Explainer({ url, health }) {
  const [state, setState] = useState({ loading: true })
  useEffect(() => {
    let live = true
    setState({ loading: true })
    api.explain(url).then((d) => live && setState({ data: d })).catch((e) => live && setState({ error: e }))
    return () => { live = false }
  }, [url])
  const d = state.data
  const ai = d && d.source !== 'template'
  return (
    <Card icon={BrainCircuit} title="In plain words"
          subtitle={ai ? `Written by Coach AI from the model's numbers only; every number is checked.` : 'Built from the model\'s numbers.'}
          right={d && <Badge tone={ai ? 'brand' : 'plain'}>{ai ? 'AI' : 'Template'}</Badge>}>
      {state.loading && <div className="space-y-2"><Skeleton className="h-4 w-full" /><Skeleton className="h-4 w-5/6" /><Skeleton className="h-4 w-4/6" />
        <p className="pt-1 text-xs text-ink3">{health?.ai ? 'Asking the AI to explain the model…' : 'Writing the explanation…'}</p></div>}
      <ErrorBox error={state.error} />
      {d && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-5 text-sm leading-relaxed">
          <p className="text-[15px] text-ink">{d.summary}</p>
          <div>
            <h3 className="mb-1 flex items-center gap-2 font-medium text-ink"><Users size={16} strokeWidth={1.5} className="text-ink3" /> For the maintainer</h3>
            <p className="text-ink2">{d.for_maintainer}</p>
          </div>
          <div>
            <h3 className="mb-1 flex items-center gap-2 font-medium text-ink"><UserPlus size={16} strokeWidth={1.5} className="text-ink3" /> For the contributor</h3>
            <ul className="list-disc space-y-1 pl-5 text-ink2">{d.for_contributor.map((t) => <li key={t}>{t}</li>)}</ul>
          </div>
          {d.note && d.note !== 'cached' && <p className="flex items-start gap-1.5 text-xs text-ink3"><Info size={12} className="mt-0.5" /> {d.note}</p>}
        </motion.div>
      )}
    </Card>
  )
}

function WhatIf({ items, risk }) {
  const helps = items.filter((w) => w.helps)
  const rest = items.filter((w) => !w.helps)
  return (
    <Card icon={Wand2} title="What-if coach" subtitle="Changes the contributor controls, re-scored by the same model. Estimates, not promises.">
      {helps.length === 0 && <p className="text-sm text-ink2">No quick change lowers the model's estimate here: the main reasons are the project's state and the author's history.</p>}
      <ul className="space-y-4">
        {helps.map((w, i) => (
          <motion.li key={w.key} {...rise(i)}>
            <div className="flex items-baseline justify-between gap-3 text-sm">
              <span className="text-ink">{w.change}</span>
              <span className="tabular shrink-0 text-ink2">{pct(risk)} <ArrowRight size={12} className="inline" /> <b className="text-ink">{pct(w.risk_after)}</b></span>
            </div>
            <div className="relative mt-2 h-2 rounded-full bg-surface2">
              <motion.div className="absolute inset-y-0 left-0 rounded-full bg-accent" initial={{ width: `${risk * 100}%` }}
                          animate={{ width: `${w.risk_after * 100}%` }} transition={{ delay: 0.4 + i * 0.1, duration: 1, ease: [0.16, 1, 0.3, 1] }} />
              <div className="absolute -top-1 h-4 w-0.5 bg-ink" style={{ left: `${risk * 100}%` }} title={`Now: ${pct(risk)}`} />
            </div>
          </motion.li>
        ))}
      </ul>
      {rest.length > 0 && (
        <details className="mt-5 text-sm text-ink3">
          <summary className="cursor-pointer hover:text-ink2">Changes the model doesn't reward for this PR ({rest.length})</summary>
          <ul className="mt-2 space-y-1">{rest.map((w) => <li key={w.key}>{w.change}: {pct(w.risk_before)} → {pct(w.risk_after)}</li>)}</ul>
          <p className="mt-2 text-xs">The model learned associations from past PRs, so a change that "raises" the estimate is not a real penalty; it just isn't a signal of success in this data.</p>
        </details>
      )}
    </Card>
  )
}

function Loading() {
  return (
    <div className="grid gap-4 lg:grid-cols-5">
      <div className="space-y-4 lg:col-span-3"><Skeleton className="h-72" /><Skeleton className="h-64" /></div>
      <div className="space-y-4 lg:col-span-2"><Skeleton className="h-80" /><Skeleton className="h-40" /></div>
      <p className="text-sm text-ink3 lg:col-span-5">Reading the pull request and the project's history from GitHub. This usually takes 5–15 seconds.</p>
    </div>
  )
}

function Result({ data, health, url }) {
  const r = data.result
  const t = health?.thresholds
  const merged = r.actual.merged_at
  const ticks = t ? [
    { label: r.newcomer_threshold_applied ? 'newcomer threshold' : 'review-later threshold', value: r.threshold_used, strong: true },
    ...(r.newcomer_threshold_applied ? [{ label: 'standard threshold', value: t.threshold_high_rest }] : []),
  ] : []
  return (
    <div className="grid gap-4 lg:grid-cols-5">
      <div className="space-y-4 lg:col-span-3">
        <motion.div {...rise(0)}>
          <Card className="ring-glow">
            <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-start">
              <div className="flex flex-col items-center">
                <RiskGauge risk={r.risk} ticks={ticks} size={210} />
                <BandChip band={r.band} />
              </div>
              <div className="min-w-0 flex-1">
                <a href={r.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-sm text-ink3 hover:text-ink">
                  <GitPullRequest size={14} /> {r.url.replace('https://github.com/', '')} <ExternalLink size={12} />
                </a>
                <h1 className="mt-2 font-display text-2xl font-medium leading-tight text-ink">{r.title}</h1>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Badge>by {r.author}</Badge>
                  <Badge>{r.first_time_in_repo ? 'first PR to this repo' : 'returning contributor'}</Badge>
                  {r.agent !== 'human' && <Badge><Bot size={12} /> {r.agent.replace('_', ' ')}</Badge>}
                </div>
                <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
                  {ticks.map((k) => (
                    <div key={k.label} className="rounded-lg bg-surface2 px-3 py-2">
                      <dt className="text-xs text-ink3">{k.label}</dt><dd className="tabular font-medium text-ink">{pct(k.value)}</dd>
                    </div>
                  ))}
                </dl>
                {r.newcomer_threshold_applied && (
                  <p className="mt-4 flex items-start gap-2 rounded-lg border border-line bg-surface2 p-3 text-sm text-ink2">
                    <ShieldCheck size={16} strokeWidth={1.5} className="mt-0.5 shrink-0 text-ink3" />
                    <span>First-time human contributor: the stricter newcomer-fair threshold applies.
                      {r.risk >= t?.threshold_high_rest && r.band !== 'review later' && <b className="text-ink"> With one threshold for everyone, this PR would have been sent to "review later".</b>}</span>
                  </p>
                )}
                {!r.outside_contributor && (
                  <p className="mt-4 flex items-start gap-2 rounded-lg border border-line bg-surface2 p-3 text-sm text-ink2">
                    <Info size={16} className="mt-0.5 shrink-0" /> This PR is by a maintainer or a bot. The model was trained on outside contributors only, so treat this score with care.
                  </p>
                )}
              </div>
            </div>
          </Card>
        </motion.div>
        <motion.div {...rise(1)}>
          <Card icon={Waypoints} title="Why the model scored it this way" subtitle="Each bar is one signal's exact contribution in the logistic-regression model.">
            <ReasonBars reasons={r.reasons} />
          </Card>
        </motion.div>
        <motion.div {...rise(2)}><WhatIf items={data.whatif} risk={r.risk} /></motion.div>
      </div>
      <div className="space-y-4 lg:col-span-2">
        <motion.div {...rise(1)}><Explainer url={url} health={health} /></motion.div>
        <motion.div {...rise(2)}>
          <Card icon={Filter} title="What the rule-based filters would do">
            <dl className="space-y-3 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-ink2">anti-slop (lite)</dt>
                <dd className="text-right text-ink">{r.anti_slop.failures} {r.anti_slop.failures === 1 ? 'check' : 'checks'} failed · {r.anti_slop.would_close ? <b>would auto-close</b> : 'allowed'}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-ink2">PR Slop Gate (lite)</dt>
                <dd className="text-right text-ink">score {r.pr_slop_gate.score.toFixed(2)} · {r.pr_slop_gate.would_label ? <b>would label as slop</b> : 'allowed'}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-ink2">Fair PR Triage</dt><dd className="text-right text-ink">orders the queue, never closes</dd></div>
            </dl>
            {r.anti_slop.failed_checks.length > 0 && <p className="mt-3 text-xs text-ink3">Failed anti-slop checks: {r.anti_slop.failed_checks.join(', ')}</p>}
          </Card>
        </motion.div>
        <motion.div {...rise(3)}>
          <Card icon={History} title="What actually happened">
            <p className="text-sm text-ink">{merged ? `Merged on ${merged.slice(0, 10)}.` : r.actual.state === 'OPEN' ? 'Still open.' : 'Closed without being merged.'}</p>
            <p className="mt-1 text-xs text-ink3">Shown for checking the model; it is never used to score.</p>
          </Card>
        </motion.div>
      </div>
    </div>
  )
}

export default function Analyze({ params, health }) {
  const [input, setInput] = useState(params.url || '')
  const [state, setState] = useState({})
  const url = params.url

  useEffect(() => {
    if (!url) { setState({}); return }
    let live = true
    setInput(url)
    setState({ loading: true })
    api.analyze(url).then((d) => live && setState({ data: d })).catch((e) => live && setState({ error: e }))
    return () => { live = false }
  }, [url])

  return (
    <div className="space-y-6">
      {!url && (
        <div className="pt-4">
          <PageTitle title="Analyze a" accent="pull request" />
          <p className="mt-2 max-w-2xl text-ink2">Paste any public GitHub pull request. The model reads it and its project's history live from GitHub.</p>
        </div>
      )}
      <form onSubmit={(e) => { e.preventDefault(); if (input.trim()) go('analyze', { url: input.trim() }) }}
            className="flex flex-col gap-2 rounded-xl border border-linestrong bg-surface p-2 sm:flex-row">
        <label className="sr-only" htmlFor="pr-url">Pull request URL</label>
        <div className="flex flex-1 items-center gap-2 px-3">
          <Search size={18} strokeWidth={1.5} className="text-ink3" />
          <input id="pr-url" value={input} onChange={(e) => setInput(e.target.value)} placeholder="https://github.com/owner/repo/pull/123"
                 className="h-11 w-full bg-transparent text-[15px] text-ink outline-none placeholder:text-ink3" />
        </div>
        <Button type="submit" disabled={state.loading}>Analyze pull request</Button>
      </form>
      {!url && (
        <div className="flex flex-wrap gap-2 text-sm">
          {EXAMPLES.map(([label, u]) => (
            <button key={u} onClick={() => go('analyze', { url: u })} className="rounded-lg border border-line px-3 py-2 text-ink2 transition-colors duration-150 hover:border-linestrong hover:text-ink">{label}</button>
          ))}
        </div>
      )}
      {state.loading && <Loading />}
      <ErrorBox error={state.error} />
      {state.data && <Result data={state.data} health={health} url={url} />}
    </div>
  )
}
