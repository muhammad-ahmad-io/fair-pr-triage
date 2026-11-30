import { useEffect, useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Scale } from 'lucide-react'
import { api, pct } from '../api'
import { PageTitle } from '../components/anim'
import { useTokens } from '../theme'
import { Card, ErrorBox, Spinner, Stat } from '../components/ui'

const SHORT = {
  'Linear SVM (calibrated)': 'Linear SVM', 'Ensemble (LR + text, XGBoost)': 'Ensemble', 'Logistic Regression + text': 'LogReg + text',
  'MLP (neural net)': 'MLP', 'Logistic Regression': 'LogReg (deployed)', 'XGBoost (newcomer-blind)': 'XGBoost, newcomer-blind',
  'Gaussian Naive Bayes': 'Naive Bayes', 'Rule: anti-slop (lite)': 'anti-slop rules', 'Rule: PR Slop Gate (lite)': 'PR Slop Gate rules', 'Dummy (prior)': 'Dummy',
}
const short = (m) => SHORT[m] || m
const CURVES = ['Linear SVM (calibrated)', 'Logistic Regression', 'XGBoost', 'Rule: anti-slop (lite)']

function ChartTooltip({ active, payload, label, xLabel, fmt = (v) => v.toFixed(3) }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-lg border border-line bg-surfacesolid px-3 py-2 text-xs text-ink shadow-lg">
      {label !== undefined && <div className="mb-1 text-ink3">{xLabel}{typeof label === 'number' ? label.toFixed(2) : label}</div>}
      {payload.map((p) => (
        <div key={p.name} className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color || p.payload?.fill }} />
          <span className="text-ink2">{p.name}</span><span className="tabular ml-auto font-medium">{fmt(p.value)}</span>
        </div>
      ))}
    </div>
  )
}

function Legend({ items }) {
  return (
    <div className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink2">
      {items.map(([label, color, dashed]) => (
        <span key={label} className="inline-flex items-center gap-1.5">
          <svg width="16" height="8" aria-hidden><line x1="0" y1="4" x2="16" y2="4" stroke={color} strokeWidth="2" strokeDasharray={dashed ? '3 3' : undefined} /></svg>
          {label}
        </span>
      ))}
    </div>
  )
}

function Curves({ data, tk }) {
  const [kind, setKind] = useState('pr')
  const colors = [tk.accent, tk.s2, tk.s3, tk.s4]
  const meta = {
    pr: { x: 'Recall', y: 'Precision', base: [[0, data.positive_rate], [1, data.positive_rate]], note: 'Higher is better. Random ranking = the dashed line.' },
    roc: { x: 'False positive rate', y: 'True positive rate', base: [[0, 0], [1, 1]], note: 'Higher is better. Random ranking = the diagonal.' },
    budget: { x: 'Share of PRs put at the back of the queue', y: 'Share of unmerged PRs caught', base: [[0, 0], [0.6, 0.6]], note: 'What a maintainer gets: random ordering catches X% at an X% budget.' },
  }[kind]
  return (
    <Card title="How well each model ranks the queue" subtitle={meta.note}
          right={<div className="flex rounded-lg border border-line p-0.5 text-xs">{[['pr', 'Precision–recall'], ['roc', 'ROC'], ['budget', 'Review budget']].map(([k, l]) =>
            <button key={k} onClick={() => setKind(k)} className={`rounded-md px-2.5 py-1 ${kind === k ? 'bg-surface2 font-medium text-ink' : 'text-ink2'}`}>{l}</button>)}</div>}>
      <Legend items={[...CURVES.map((m, i) => [short(m), colors[i]]), ['random', tk['ink-3'], true]]} />
      <div className="h-72">
        <ResponsiveContainer>
          <LineChart margin={{ top: 8, right: 12, bottom: 18, left: 0 }}>
            <CartesianGrid stroke={tk.line} vertical={false} />
            <XAxis type="number" dataKey="x" domain={[0, kind === 'budget' ? 0.6 : 1]} tickFormatter={(v) => pct(v)} stroke={tk['ink-3']} tick={{ fontSize: 11 }}
                   label={{ value: meta.x, position: 'insideBottom', offset: -10, fill: tk['ink-2'], fontSize: 12 }} />
            <YAxis type="number" domain={[0, 1]} tickFormatter={(v) => pct(v)} stroke={tk['ink-3']} tick={{ fontSize: 11 }} width={44} />
            <Tooltip content={<ChartTooltip xLabel={`${meta.x}: `} fmt={(v) => pct(v)} />} />
            <Line data={meta.base.map(([x, y]) => ({ x, y }))} dataKey="y" name="random" stroke={tk['ink-3']} strokeDasharray="4 4" strokeWidth={1.5} dot={false} isAnimationActive={false} />
            {CURVES.map((m, i) => (
              <Line key={m} data={data.curves[m][kind].map(([x, y]) => ({ x, y }))} dataKey="y" name={short(m)} stroke={colors[i]}
                    strokeWidth={2} dot={false} activeDot={{ r: 4, stroke: tk['chart-surface'], strokeWidth: 2 }} isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  )
}

function Fairness({ data, tk }) {
  const d = data.deployed
  const [tRest, setRest] = useState(d.threshold_high_rest)
  const [tNew, setNew] = useState(d.threshold_high_newcomer)
  const m = useMemo(() => {
    const { score, y, newcomer } = data.test
    let fpN = 0, gN = 0, fpR = 0, gR = 0, flagged = 0, tp = 0, pos = 0
    for (let i = 0; i < score.length; i++) {
      const f = score[i] >= (newcomer[i] ? tNew : tRest)
      if (f) flagged++
      if (y[i] === 1) { pos++; if (f) tp++ }
      else if (newcomer[i]) { gN++; if (f) fpN++ }
      else { gR++; if (f) fpR++ }
    }
    return { fprNew: fpN / gN, fprRest: fpR / gR, flagRate: flagged / score.length, recall: tp / pos, precision: flagged ? tp / flagged : 0, nNew: gN }
  }, [data, tRest, tNew])
  const ratio = m.fprRest > 0 ? m.fprNew / m.fprRest : Infinity
  const bars = [{ group: 'First-time humans', v: m.fprNew, fill: tk.accent }, { group: 'Everyone else', v: m.fprRest, fill: tk.s2 }]
  const preset = (r, n) => { setRest(r); setNew(n) }
  const top = Math.max(0.1, Math.ceil(Math.max(m.fprNew, m.fprRest) * 10) / 10)  // clean 10% steps
  return (
    <Card title={<span className="inline-flex items-center gap-2"><Scale size={16} /> Fairness explorer</span>}
          subtitle={`The deployed model's real predictions on ${data.test.y.length.toLocaleString()} held-out PRs. Move the thresholds and watch who gets wrongly pushed back.`}>
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-6">
          <div className="flex flex-wrap gap-2 text-xs">
            <button onClick={() => preset(d.threshold_high_rest, d.threshold_high_rest)} className="rounded-full border border-line px-3 py-1 text-ink2 hover:text-ink">One threshold for everyone</button>
            <button onClick={() => preset(d.threshold_high_rest, d.threshold_high_newcomer)} className="rounded-full border border-accent px-3 py-1 text-ink">Deployed fair thresholds</button>
          </div>
          {[['Threshold for everyone else', tRest, setRest], ['Threshold for first-time human contributors', tNew, setNew]].map(([label, v, set]) => (
            <label key={label} className="block text-sm">
              <div className="flex justify-between text-ink2"><span>{label}</span><span className="tabular font-medium text-ink">{pct(v, 1)}</span></div>
              <input type="range" min="0.3" max="0.99" step="0.0025" value={v} onChange={(e) => set(Number(e.target.value))} className="mt-1 w-full" />
            </label>
          ))}
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <div><dt className="text-ink3">PRs flagged "review later"</dt><dd className="tabular font-medium text-ink">{pct(m.flagRate, 1)}</dd></div>
            <div><dt className="text-ink3">Unmerged PRs caught (recall)</dt><dd className="tabular font-medium text-ink">{pct(m.recall, 1)}</dd></div>
            <div><dt className="text-ink3">Flagged that were unmerged (precision)</dt><dd className="tabular font-medium text-ink">{pct(m.precision, 1)}</dd></div>
            <div><dt className="text-ink3">Unfairness ratio (1 = equal)</dt><dd className="tabular font-medium text-ink">{Number.isFinite(ratio) ? `${ratio.toFixed(1)}×` : '—'}</dd></div>
          </dl>
        </div>
        <div>
          <div className="mb-1 text-sm font-medium text-ink">Good PRs wrongly pushed back (false-positive rate)</div>
          <div className="mb-2 flex gap-4 text-xs text-ink2">
            {bars.map((b) => <span key={b.group} className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: b.fill }} />{b.group}</span>)}
          </div>
          <div className="h-56">
            <ResponsiveContainer>
              <BarChart data={bars} margin={{ top: 20, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid stroke={tk.line} vertical={false} />
                <XAxis dataKey="group" stroke={tk['ink-3']} tick={{ fontSize: 12, fill: tk['ink-2'] }} />
                <YAxis domain={[0, top]} ticks={[0, top / 4, top / 2, (3 * top) / 4, top]} tickFormatter={(v) => pct(v, top < 0.2 ? 1 : 0)} stroke={tk['ink-3']} tick={{ fontSize: 11 }} width={48} />
                <Tooltip cursor={{ fill: tk['surface-2'] }} content={<ChartTooltip fmt={(v) => pct(v, 1)} />} />
                <Bar dataKey="v" name="false-positive rate" barSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false}
                     label={{ position: 'top', formatter: (v) => pct(v, 1), fill: tk.ink, fontSize: 12 }}>
                  {bars.map((b) => <Cell key={b.group} fill={b.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2 text-xs text-ink3">Based on {m.nNew} merged first-time PRs in the test period. Thresholds in the deployed tool were chosen on training data only.</p>
        </div>
      </div>
    </Card>
  )
}

export default function Lab() {
  const [state, setState] = useState({ loading: true })
  const tk = useTokens()
  useEffect(() => { api.insights().then((d) => setState({ data: d })).catch((e) => setState({ error: e })) }, [])
  if (state.loading) return <Spinner label="Loading the evaluation results…" />
  if (state.error) return <ErrorBox error={state.error} />
  const d = state.data
  const rows = d.comparison
  const ranked = [...rows].sort((a, b) => b.pr_auc - a.pr_auc)
  const best = ranked[0]
  const bestAcc = [...rows].filter((r) => r.accuracy_acc_threshold != null).sort((a, b) => b.accuracy_acc_threshold - a.accuracy_acc_threshold)[0]
  const deployed = rows.find((r) => r.model === d.deployed.model_name)
  const barData = ranked.map((r) => ({ model: short(r.model), v: r.pr_auc }))

  return (
    <div className="space-y-6">
      <div>
        <PageTitle title="Every number, tested on" accent="pull requests no model saw" />
        <p className="mt-4 max-w-3xl text-ink2">
          Every number here comes from the held-out test set: the {d.split.rows_test.toLocaleString()} newest PRs, which no model saw during
          training or tuning. Thresholds were chosen on training data only.
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-4">
        <Stat label="Best PR-AUC" value={best.pr_auc.toFixed(3)} note={short(best.model)} />
        <Stat label="Best accuracy" value={pct(bestAcc.accuracy_acc_threshold, 1)} note={`${short(bestAcc.model)}; always guessing "merged" scores ${pct(1 - d.positive_rate, 1)}`} />
        <Stat label="Random ranking PR-AUC" value={d.positive_rate.toFixed(3)} note="the baseline to beat" />
        <Stat label="Deployed model" value={deployed.pr_auc.toFixed(3)} note={`${d.deployed.model_name}: exact explanations`} />
      </div>
      <Card title="PR-AUC by model, test set" subtitle="How well pull requests that won't be merged are ranked above the ones that will. Dashed line: random ordering. Highlighted: the deployed model">
        <div style={{ height: barData.length * 30 + 30 }}>
          <ResponsiveContainer>
            <BarChart data={barData} layout="vertical" margin={{ top: 4, right: 40, bottom: 4, left: 8 }}>
              <CartesianGrid stroke={tk.line} horizontal={false} />
              <XAxis type="number" domain={[0, 1]} stroke={tk['ink-3']} tick={{ fontSize: 11 }} />
              <YAxis type="category" dataKey="model" width={160} stroke={tk['ink-3']} tick={{ fontSize: 12, fill: tk['ink-2'] }} />
              <Tooltip cursor={{ fill: tk['surface-2'] }} content={<ChartTooltip />} />
              <ReferenceLine x={d.positive_rate} stroke={tk['ink-3']} strokeDasharray="4 4" label={{ value: 'random', position: 'top', fill: tk['ink-3'], fontSize: 11 }} />
              <Bar dataKey="v" name="PR-AUC" barSize={16} radius={[0, 4, 4, 0]} isAnimationActive={false}
                   label={{ position: 'right', formatter: (v) => v.toFixed(3), fill: tk['ink-2'], fontSize: 11 }}>
                {barData.map((b) => <Cell key={b.model} fill={b.model === 'LogReg (deployed)' ? tk.accent : tk['ink-3']} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
      <Curves data={d} tk={tk} />
      <Fairness data={d} tk={tk} />
      <Card title="All results (table view)">
        <div className="overflow-x-auto">
          <table className="tabular w-full text-sm">
            <thead><tr className="border-b border-line text-right text-xs text-ink3">
              <th className="py-2 text-left font-medium">Model</th><th className="font-medium">PR-AUC</th><th className="font-medium">ROC-AUC</th><th className="font-medium">Accuracy</th>
              <th className="font-medium">Precision</th><th className="font-medium">Recall</th><th className="font-medium">Recall@20%</th><th className="font-medium">Newcomer FPR ratio</th>
            </tr></thead>
            <tbody>{ranked.map((r) => (
              <tr key={r.model} className={`border-b border-line text-right ${r.model === d.deployed.model_name ? 'font-medium text-ink' : 'text-ink2'}`}>
                <td className="py-2 text-left">{r.model}{r.model === d.deployed.model_name ? ' (deployed)' : ''}</td>
                <td>{r.pr_auc.toFixed(3)}</td><td>{r.roc_auc.toFixed(3)}</td><td>{r.accuracy_acc_threshold != null ? pct(r.accuracy_acc_threshold, 1) : '–'}</td>
                <td>{r.precision != null ? r.precision.toFixed(3) : '–'}</td><td>{r.recall != null ? r.recall.toFixed(3) : '–'}</td>
                <td>{r.recall_at_20pct.toFixed(3)}</td><td>{r.budget20_fpr_ratio_ft_vs_rest != null ? `${r.budget20_fpr_ratio_ft_vs_rest.toFixed(1)}×` : '–'}</td>
              </tr>))}</tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
