import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { ArrowUp, BookOpen, Info, MessageCircleQuestion, BrainCircuit } from 'lucide-react'
import { api } from '../api'
import { PageTitle } from '../components/anim'
import { Badge, ErrorBox, Skeleton } from '../components/ui'

const EXAMPLES = [
  'Why not 85% accuracy?',
  'How did you make the model fair to first-time contributors?',
  'Which dataset did you use and how big is it?',
  'How did you avoid data leakage?',
  'Why did you deploy logistic regression instead of the SVM?',
]

function Answer({ d }) {
  const ai = d.source !== 'search'
  return (
    <div className="glass rounded-xl p-6">
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-2 text-sm font-medium text-ink">
          {ai ? <><BrainCircuit size={16} strokeWidth={1.5} className="text-ink3" /> Answer</> : <><BookOpen size={16} strokeWidth={1.5} className="text-ink3" /> From the docs</>}
        </span>
        <Badge tone={ai ? 'brand' : 'plain'}>{ai ? 'Coach AI' : 'docs search'}</Badge>
      </div>
      <div className="whitespace-pre-line text-sm leading-relaxed text-ink2">{d.answer}</div>
      {d.sections.length > 0 && <div className="mt-4 flex flex-wrap gap-2 text-xs">{d.sections.map((s) => <Badge key={s}>§ {s}</Badge>)}</div>}
      {d.note && d.note !== 'cached' && <p className="mt-3 flex items-start gap-1.5 text-xs text-ink3"><Info size={12} className="mt-0.5" /> {d.note}</p>}
    </div>
  )
}

export default function Ask({ health }) {
  const [q, setQ] = useState('')
  const [thread, setThread] = useState([])  // [{question, answer?, error?}]
  const busy = thread.some((t) => !t.answer && !t.error)
  const end = useRef(null)
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [thread])

  const ask = (question) => {
    question = question.trim()
    if (!question || busy) return
    setQ('')
    setThread((t) => [...t, { question }])
    api.ask(question)
      .then((a) => setThread((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, answer: a } : x))))
      .catch((e) => setThread((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, error: e } : x))))
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 pt-4">
      <div className="text-center">
        <img src="/media/ask.webp" alt="" aria-hidden width="168" height="168"
             className="mx-auto -mb-2 h-[168px] w-[168px] object-cover"
             style={{ maskImage: 'radial-gradient(circle, black 45%, transparent 70%)', WebkitMaskImage: 'radial-gradient(circle, black 45%, transparent 70%)' }} />
                <PageTitle title="Ask about" accent="the project" center />
        <p className="mx-auto mt-2 max-w-xl text-ink2">
          Answers come only from the project's documentation and measured results.{' '}
          {health?.ai ? 'The AI must quote numbers exactly as the documentation states them, or its answer is replaced by the documentation itself.' : 'Without an AI key, the matching documentation sections are shown.'}
        </p>
      </div>

      {thread.length === 0 && (
        <div className="flex flex-wrap justify-center gap-2 text-sm">
          {EXAMPLES.map((e) => <button key={e} onClick={() => ask(e)} className="rounded-lg border border-line px-3 py-2 text-ink2 transition-colors duration-150 hover:border-linestrong hover:text-ink">{e}</button>)}
        </div>
      )}

      <div className="space-y-4">
        <AnimatePresence initial={false}>
          {thread.map((t, i) => (
            <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-3">
              <div className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-tr-md bg-accent px-4 py-2.5 text-sm text-accentink">{t.question}</div>
              {t.answer && <Answer d={t.answer} />}
              {t.error && <ErrorBox error={t.error} />}
              {!t.answer && !t.error && <div className="glass space-y-2 rounded-2xl p-5"><Skeleton className="h-3.5 w-11/12" /><Skeleton className="h-3.5 w-4/5" /><Skeleton className="h-3.5 w-3/5" /></div>}
            </motion.div>
          ))}
        </AnimatePresence>
        <div ref={end} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); ask(q) }} className="glass ring-glow sticky bottom-4 flex items-center gap-2 rounded-2xl p-2">
        <label className="sr-only" htmlFor="q">Question</label>
        <input id="q" value={q} onChange={(e) => setQ(e.target.value)} maxLength={300} placeholder="Ask about the data, models, results or fairness…"
               className="flex-1 bg-transparent px-3 py-2.5 text-sm text-ink outline-none placeholder:text-ink3" />
        <button type="submit" disabled={busy || !q.trim()} aria-label="Ask"
                className="grid h-10 w-10 place-items-center rounded-xl bg-accent text-accentink disabled:opacity-40"><ArrowUp size={18} /></button>
      </form>
    </div>
  )
}
