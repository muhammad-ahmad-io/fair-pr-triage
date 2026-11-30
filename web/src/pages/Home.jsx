import { lazy, Suspense, useEffect, useState } from 'react'
import { motion, useMotionValue, useSpring, useTransform } from 'motion/react'
import { Check, CheckCircle2, Copy, Gauge, GitMerge, GitPullRequest, GitPullRequestClosed, ListOrdered, MessageCircleQuestion, Scale, Search, ShieldCheck, BrainCircuit, Star, Wand2, XCircle } from 'lucide-react'
import { go } from '../App'
import { useCalm } from '../motionPref'
import { BandChip, Button, CountUp, Reveal, RiskGauge } from '../components/ui'

const Hero3D = lazy(() => import('../components/Hero3D'))  // three.js loads only on the landing page
import Logo from '../components/Logo'
import { ContribGrid, DiffBlock, GlowBorder } from '../components/anim'
import Aurora from '../components/Aurora'

// Layout and visual pass follow unslop by Damir Sokolovsky (@heydamir), CC BY 4.0.
// A real scored pull request from the test period: juliasymbolics/symbolicutils.jl#1122 (merged; a first contribution).
const SAMPLE = {
  title: 'Add trig_reduce: opt-in product-to-sum and power reduction', repo: 'JuliaSymbolics/SymbolicUtils.jl', number: 1122,
  url: 'https://github.com/juliasymbolics/symbolicutils.jl/pull/1122', risk: 0.79,
  reasons: [['Size compared with what this project usually merges: 44.5 times larger', 0.83], ['Merged pull requests from this author here: none yet', 0.71],
    ['Outcome of the author\'s last pull request here: none yet', 0.43], ['Outside pull requests waiting in this project: 5', -0.22], ['Title length: 90 characters', -0.16]],
}
const EASE = [0.22, 1, 0.36, 1]
const H2 = 'font-display text-[32px] font-medium leading-[1.1] tracking-[-0.02em] text-ink sm:text-[40px]'

// Pull request state pill, in the theme: lime for merged and open, coral for closed.
function StatePill({ state }) {
  const s = { merged: ['#d9ee50', GitMerge, 'Merged'], closed: ['#ff6568', GitPullRequestClosed, 'Closed'], open: ['#d9ee50', GitPullRequest, 'Open'] }[state]
  const Icon = s[1]
  return (
    <span className="inline-flex h-7 items-center gap-1.5 rounded-full px-3 text-[13px] font-semibold text-[#111113]" style={{ background: s[0] }}>
      <Icon size={16} strokeWidth={1.5} /> {s[2]}
    </span>
  )
}

// Moment 1: the bot's review of a real pull request, the one place on the page with full-strength colour.
function ReviewCard({ media }) {
  const calm = useCalm()
  const max = 0.83
  return (
    <GlowBorder>
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-6 py-4">
        <StatePill state="merged" />
        <h3 className="text-[17px] font-medium text-ink">{SAMPLE.title} <span className="font-normal text-ink3">#{SAMPLE.number}</span></h3>
        <span className="w-full text-sm text-ink3">{SAMPLE.repo}, opened by a first-time contributor</span>
      </div>
      <div className="flex gap-4 p-6">
        <div className="hidden pt-1 sm:block"><Logo size={32} media={media} /></div>
        <div className="flex-1 overflow-hidden rounded-xl border border-line">
          <div className="flex items-center gap-2 border-b border-line bg-surface2 px-4 py-2 text-sm">
            <span className="font-medium text-ink">fair-pr-triage</span>
            <span className="rounded-md border border-line px-1.5 text-xs text-ink3">bot</span>
            <span className="text-ink3">reviewed this pull request</span>
          </div>
          <div className="grid gap-8 p-6 md:grid-cols-[auto_1fr]">
            <div className="flex flex-col items-center">
              <RiskGauge risk={SAMPLE.risk} ticks={[{ label: 'newcomer', value: 0.876, strong: true }, { label: 'standard', value: 0.669 }]} size={200} />
              <BandChip band="normal" />
              <div className="mt-3 flex items-center gap-2 text-sm text-ink3"><ShieldCheck size={16} strokeWidth={1.5} /> Newcomer threshold 88%</div>
            </div>
            <ul className="space-y-4">
              {SAMPLE.reasons.map(([label, e], i) => {
                const up = e > 0
                return (
                  <li key={label}>
                    <div className="flex justify-between gap-4 text-[15px]">
                      <span className="text-ink">{label}</span>
                      <span className="shrink-0 text-[13px] text-ink3"><span style={{ color: up ? 'var(--raise)' : 'var(--lower)' }}>{up ? '▲' : '▼'}</span> {up ? 'raises risk' : 'lowers risk'}</span>
                    </div>
                    <div className="relative mt-2 h-2 rounded-full bg-surface3">
                      <div className="absolute inset-y-0 left-1/2 w-px bg-linestrong" />
                      <motion.div initial={calm ? false : { scaleX: 0 }} whileInView={{ scaleX: 1 }} viewport={{ once: true }}
                                  transition={{ delay: 0.1 + i * 0.05, duration: 0.4, ease: EASE }}
                                  className={`absolute inset-y-0 rounded-full ${up ? 'left-1/2 origin-left' : 'right-1/2 origin-right'}`}
                                  style={{ width: `${(Math.abs(e) / max) * 50}%`, background: up ? 'var(--bar-raise)' : 'var(--bar-lower)', boxShadow: up ? 'var(--glow-raise)' : 'var(--glow-lower)' }} />
                    </div>
                  </li>
                )
              })}
            </ul>
          </div>
        </div>
      </div>
      <div className="space-y-2 border-t border-line px-6 py-4 text-[15px] text-ink2">
        <div className="flex items-center gap-2"><XCircle size={16} strokeWidth={1.5} className="shrink-0 text-[var(--raise)]" /><span>anti-slop (lite) would have closed this pull request: 4 checks failed</span></div>
        <div className="flex items-center gap-2"><GitMerge size={16} strokeWidth={1.5} className="shrink-0 text-[var(--accent)]" /><span>The maintainers merged it 17 days later</span></div>
      </div>
    </GlowBorder>
  )
}

// ------------------------------------------------------------------ 3D headline and explainer

const REPO = 'https://github.com/muhammad-ahmad-io/fair-pr-triage'

function Eyebrow() {
  const calm = useCalm()
  return (
    <motion.a href={REPO} target="_blank" rel="noreferrer" initial={calm ? false : { opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, ease: EASE }}
              className="group mb-8 inline-flex h-9 items-center gap-2 rounded-full border border-line bg-surface/80 pl-2 pr-4 text-sm text-ink2 backdrop-blur transition-colors duration-200 hover:border-[var(--lime)] hover:text-ink">
      <span className="grid h-6 w-6 place-items-center rounded-full bg-[var(--lime)] text-[#111113]"><Star size={13} strokeWidth={2.2} /></span>
      Open source on GitHub, MIT licence
    </motion.a>
  )
}

// The headline is set in extruded 3D letters that tilt with the mouse; each word flips up into place.
function Headline3D() {
  const calm = useCalm()
  const mx = useMotionValue(0), my = useMotionValue(0)
  const rx = useSpring(useTransform(my, (v) => v * -9), { stiffness: 110, damping: 18 })
  const ry = useSpring(useTransform(mx, (v) => v * 12), { stiffness: 110, damping: 18 })
  useEffect(() => {
    if (calm) return
    const on = (e) => { mx.set(e.clientX / window.innerWidth - 0.5); my.set(e.clientY / window.innerHeight - 0.5) }
    window.addEventListener('pointermove', on)
    return () => window.removeEventListener('pointermove', on)
  }, [calm, mx, my])
  const lines = [['Rank the queue.', 'h3d-white'], ['Keep newcomers', 'h3d-lime'], ['in it.', 'h3d-lime']]
  let k = 0
  return (
    <motion.h1 style={calm ? {} : { rotateX: rx, rotateY: ry, transformPerspective: 1100 }}
               className="font-display text-[clamp(44px,6.4vw,86px)] font-semibold leading-[1.14] tracking-[-0.02em]"
               aria-label="Rank the queue. Keep newcomers in it.">
      {lines.map(([text, cls]) => (
        <span key={text} className="block" aria-hidden style={{ perspective: 800 }}>
          {text.split(' ').map((w) => {
            const i = k++
            return (
              <motion.span key={w + i} className={`mr-[0.22em] inline-block ${cls}`} style={{ transformOrigin: '50% 100%' }}
                           initial={calm ? false : { opacity: 0, rotateX: -95, y: 24 }} animate={{ opacity: 1, rotateX: 0, y: 0 }}
                           transition={{ delay: 0.15 + i * 0.08, duration: 0.9, ease: EASE }}>
                {w}
              </motion.span>
            )
          })}
        </span>
      ))}
    </motion.h1>
  )
}

// A card that tilts toward the cursor in 3D, with a lime light that follows the pointer.
function TiltCard({ children, className = '' }) {
  const calm = useCalm()
  const mx = useMotionValue(0.5), my = useMotionValue(0.5)
  const rx = useSpring(useTransform(my, (v) => (v - 0.5) * -14), { stiffness: 160, damping: 16 })
  const ry = useSpring(useTransform(mx, (v) => (v - 0.5) * 14), { stiffness: 160, damping: 16 })
  const light = useTransform([mx, my], ([x, y]) => `radial-gradient(420px circle at ${x * 100}% ${y * 100}%, rgba(217,238,80,0.16), transparent 45%)`)
  const onMove = (e) => {
    if (calm) return
    const b = e.currentTarget.getBoundingClientRect()
    mx.set((e.clientX - b.left) / b.width); my.set((e.clientY - b.top) / b.height)
  }
  const reset = () => { mx.set(0.5); my.set(0.5) }
  return (
    <motion.div onMouseMove={onMove} onMouseLeave={reset} style={calm ? {} : { rotateX: rx, rotateY: ry, transformPerspective: 900 }}
                className={`relative overflow-hidden rounded-3xl border border-line bg-surface p-8 ${className}`}>
      {!calm && <motion.div className="pointer-events-none absolute inset-0" style={{ background: light }} aria-hidden />}
      <div className="relative" style={{ transform: 'translateZ(40px)' }}>{children}</div>
    </motion.div>
  )
}

function Orb({ icon: Icon }) {
  return (
    <span className="relative grid h-14 w-14 place-items-center rounded-2xl text-[#111113]"
          style={{ background: 'radial-gradient(circle at 30% 25%, #f4fbc9, #d9ee50 45%, #8c9e21 100%)',
                   boxShadow: 'inset 0 -6px 12px rgba(0,0,0,0.25), inset 0 3px 6px rgba(255,255,255,0.6), 0 14px 30px -10px rgba(217,238,80,0.6)' }}>
      <Icon size={24} strokeWidth={2} />
    </span>
  )
}

const STEPS = [
  [GitPullRequest, 'Point it at a pull request', 'Paste any public pull request or a whole repository. It reads the pull request and the project\'s history from GitHub, live.'],
  [Gauge, 'Get a score with every reason', 'A model trained on 11,628 real outcomes estimates how likely the pull request is to stay unmerged, and shows each signal that moved the score.'],
  [ShieldCheck, 'Keep newcomers in the queue', 'First-time contributors get their own, fairness-tested threshold. Nothing is ever closed: the score only orders the queue.'],
]

const WORKFLOW = `on:
  pull_request_target:
    types: [opened, reopened, ready_for_review]
jobs:
  triage:
    runs-on: ubuntu-latest
    steps:
      - uses: muhammad-ahmad-io/fair-pr-triage@v0.1.0`

function Explainer() {
  const [copied, setCopied] = useState(false)
  const copy = () => { navigator.clipboard?.writeText(WORKFLOW).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1600) }) }
  return (
    <section className="mx-auto max-w-6xl px-6 pt-32">
      <div className="max-w-3xl">
        <h2 className={H2}>What <span className="text-aurora">Fair PR Triage</span> is</h2>
        <p className="mt-6 text-lg leading-[1.6] text-ink2">
          An open-source triage tool for maintainers who get more pull requests than they can review. It puts the ones most
          likely to land at the front, explains every score, and makes sure a first contribution is not buried just because
          the author is new.
        </p>
      </div>
      <div className="mt-12 grid gap-6 md:grid-cols-3" style={{ perspective: 1200 }}>
        {STEPS.map(([Icon, title, body]) => (
          <TiltCard key={title}>
            <Orb icon={Icon} />
            <h3 className="mt-6 text-xl font-medium text-ink">{title}</h3>
            <p className="mt-3 text-[15px] leading-[1.6] text-ink2">{body}</p>
          </TiltCard>
        ))}
      </div>
      <div className="mt-6 grid gap-6 md:grid-cols-[1fr_1.2fr]">
        <TiltCard>
          <h3 className="text-xl font-medium text-ink">Use it three ways</h3>
          <ul className="mt-5 space-y-4 text-[15px] text-ink2">
            <li className="flex gap-3"><span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-[var(--lime)]" /><span><b className="font-medium text-ink">GitHub Action:</b> scores every new pull request and writes the result to the job summary. Contributors never see a score.</span></li>
            <li className="flex gap-3"><span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-[var(--lime)]" /><span><b className="font-medium text-ink">This web app:</b> analyze a single pull request or rank a repository's open queue.</span></li>
            <li className="flex gap-3"><span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-[var(--lime)]" /><span><b className="font-medium text-ink">Python package:</b> install it from GitHub with pip and score pull requests from your own scripts.</span></li>
          </ul>
        </TiltCard>
        <div className="overflow-hidden rounded-3xl border border-line bg-[#0a0a0c]">
          <div className="flex items-center justify-between border-b border-line px-5 py-3">
            <span className="font-mono text-[13px] text-ink3">.github/workflows/fair-pr-triage.yml</span>
            <button onClick={copy} className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1 text-xs text-ink2 transition-colors hover:border-[var(--lime)] hover:text-ink">
              {copied ? <Check size={13} /> : <Copy size={13} />} {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
          <pre className="overflow-x-auto p-5 font-mono text-[13px] leading-6 text-ink2"><code>{WORKFLOW.split('\n').map((l, i) => (
            <span key={i} className="block">{l.includes('uses:') ? <>{l.split('uses:')[0]}<span className="text-ink3">uses:</span> <span className="text-[var(--lime)]">{l.split('uses: ')[1]}</span></> : l}</span>
          ))}</code></pre>
        </div>
      </div>
    </section>
  )
}

// ------------------------------------------------------------------ hero: moving scene, text on its calm side, product rising from the bottom

// Artwork follows the mouse (parallax) and live 3D glass shards and particles drift in front of it.
// Everything stops when the visitor turns animations off or prefers reduced motion.
function HeroArt({ media }) {
  const calm = useCalm()
  const mx = useMotionValue(0), my = useMotionValue(0)
  const sx = useSpring(mx, { stiffness: 60, damping: 20 }), sy = useSpring(my, { stiffness: 60, damping: 20 })
  const x = useTransform(sx, (v) => v * -26), y = useTransform(sy, (v) => v * -16)
  const rotY = useTransform(sx, (v) => v * 5), rotX = useTransform(sy, (v) => v * -4)
  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect()
    mx.set((e.clientX - r.left) / r.width - 0.5)
    my.set((e.clientY - r.top) / r.height - 0.5)
  }
  return (
    <div className="pointer-events-auto relative h-full w-full overflow-hidden" style={{ perspective: 1400 }} onMouseMove={calm ? undefined : onMove}>
      {media?.hero_image && (
        <motion.div className="absolute -inset-10" style={calm ? {} : { x, y, rotateY: rotY, rotateX: rotX }}>
          <motion.img src="/media/hero.webp" srcSet="/media/hero-1024.webp 1024w, /media/hero.webp 2048w" sizes="100vw" alt=""
                      className="h-full w-full object-cover object-[75%_40%]"
                      initial={calm ? false : { opacity: 0, scale: 1.12 }} animate={{ opacity: 0.85, scale: 1.04 }}
                      transition={{ duration: 1.8, ease: EASE }} />
        </motion.div>
      )}
      <div className="absolute inset-0 mix-blend-screen"><Aurora /></div>
      {!calm && <div className="absolute inset-y-0 right-0 hidden w-[65%] md:block"><Suspense fallback={null}><Hero3D overlay={!!media?.hero_image} /></Suspense></div>}
      <div className="pointer-events-none absolute inset-0" style={{ background: 'linear-gradient(90deg, var(--bg) 0%, var(--bg) 32%, color-mix(in srgb, var(--bg) 75%, transparent) 52%, transparent 80%)' }} />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-64" style={{ background: 'linear-gradient(0deg, var(--bg), transparent)' }} />
    </div>
  )
}


function Hero({ media }) {
  const calm = useCalm()
  const [url, setUrl] = useState('')
  const after = calm ? false : { opacity: 0, y: 8 }
  return (
    <section className="relative isolate overflow-hidden">
      <div className="absolute inset-x-0 top-0 -z-10 h-[820px]" aria-hidden><HeroArt media={media} /></div>
      <div className="mx-auto max-w-6xl px-6 pt-24 sm:pt-32">
        <div className="max-w-[720px]">
          <Eyebrow />
          <Headline3D />
          <motion.p initial={after} animate={{ opacity: 1, y: 0 }} transition={{ delay: calm ? 0 : 0.9, duration: 0.5, ease: EASE }}
                    className="mt-8 max-w-[36rem] text-lg leading-[1.6] text-ink2">
            Fair PR Triage estimates whether a pull request will be merged within 30 days and shows every reason behind the
            estimate. It needs much stronger evidence before it moves a first-time contributor to the back of the queue, and it
            never closes anything.
          </motion.p>
          <motion.div initial={after} animate={{ opacity: 1, y: 0 }} transition={{ delay: calm ? 0 : 1.05, duration: 0.5, ease: EASE }}>
            <form onSubmit={(e) => { e.preventDefault(); go('analyze', url.trim() ? { url: url.trim() } : {}) }}
                  className="mt-8 flex max-w-[640px] flex-col gap-2 rounded-xl border border-linestrong bg-surface p-2 sm:flex-row">
              <label className="sr-only" htmlFor="hero-url">Pull request link</label>
              <div className="flex flex-1 items-center gap-2 px-3">
                <Search size={18} strokeWidth={1.5} className="text-ink3" />
                <input id="hero-url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="Pull request link"
                       className="h-11 w-full bg-transparent text-[15px] text-ink outline-none placeholder:text-ink3" />
              </div>
              <Button type="submit">Analyze pull request</Button>
            </form>
            <button onClick={() => go('queue')} className="mt-4 text-[15px] text-ink2 underline decoration-[var(--line-strong)] underline-offset-4 transition-colors duration-150 hover:text-ink">
              Or rank a whole repository
            </button>
          </motion.div>
        </div>
        <motion.div initial={after} animate={{ opacity: 1, y: 0 }} transition={{ delay: calm ? 0 : 1.2, duration: 0.6, ease: EASE }} className="mt-20">
          <ReviewCard media={media} />
          <div className="mt-4 flex justify-end">
            <button onClick={() => go('analyze', { url: SAMPLE.url })} className="text-[15px] text-ink2 underline decoration-[var(--line-strong)] underline-offset-4 transition-colors duration-150 hover:text-ink">
              Open the full analysis of this pull request
            </button>
          </div>
        </motion.div>
      </div>
    </section>
  )
}

// ------------------------------------------------------------------ sections

function Results() {
  const L = (a, b, c = '') => `${a.padEnd(27)}${b.padEnd(13)}${c}`
  return (
    <section className="mx-auto max-w-6xl px-6 pt-32">
      <div className="grid gap-12 lg:grid-cols-[1fr_1.35fr] lg:items-center">
        <div>
          <h2 className={H2}>Measured on pull requests it had <span className="text-aurora">never seen</span></h2>
          <p className="mt-6 max-w-[34rem] text-lg leading-[1.6] text-ink2">
            Every model was trained on older pull requests and tested on the 3,489 newest ones. Here is the difference it makes,
            written the way a reviewer reads a change.
          </p>
        </div>
        <DiffBlock title="results/test-set.diff" lines={[
          ['@', '@@ ranking pull requests that will not be merged @@'],
          [' ', L('random ordering', 'PR-AUC 0.33', 'accuracy 67%')],
          ['-', L('anti-slop rules', 'PR-AUC 0.38', 'about chance')],
          ['+', L('Fair PR Triage, best model', 'PR-AUC 0.79', 'accuracy 82%')],
          ['@', '@@ good first contributions sent to "review later" @@'],
          ['-', L('one threshold for everyone', '43%')],
          ['+', L('newcomer-fair threshold', '6%', 'everyone else 6.5%')],
        ]} />
      </div>
    </section>
  )
}

// The fairness scale as a 3D object: it floats, sways, and tilts toward the cursor, with a lime glow under it.
function FloatingScale() {
  const calm = useCalm()
  const mx = useMotionValue(0), my = useMotionValue(0)
  const rx = useSpring(useTransform(my, (v) => v * -18), { stiffness: 90, damping: 14 })
  const ry = useSpring(useTransform(mx, (v) => v * 26), { stiffness: 90, damping: 14 })
  const onMove = (e) => {
    if (calm) return
    const b = e.currentTarget.getBoundingClientRect()
    mx.set((e.clientX - b.left) / b.width - 0.5); my.set((e.clientY - b.top) / b.height - 0.5)
  }
  return (
    <div className="mx-auto mb-12 flex w-full max-w-[520px] justify-center" style={{ perspective: 1000 }}
         onMouseMove={onMove} onMouseLeave={() => { mx.set(0); my.set(0) }}>
      <motion.div style={calm ? {} : { rotateX: rx, rotateY: ry, transformStyle: 'preserve-3d' }} className="relative w-full">
        <motion.div animate={calm ? {} : { y: [0, -14, 0], rotateZ: [-1.2, 1.2, -1.2] }}
                    transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }} className="relative">
          <div className="absolute inset-x-[18%] bottom-[8%] h-10 rounded-[50%] bg-[rgba(217,238,80,0.35)] blur-2xl" aria-hidden />
          <img src="/media/scale.webp" alt="A glass scale holding two equal stacks: first-time contributors and everyone else, judged the same"
               loading="lazy" className="relative w-full"
               style={{ maskImage: 'radial-gradient(ellipse 50% 50% at 50% 48%, black 38%, transparent 74%)', WebkitMaskImage: 'radial-gradient(ellipse 50% 50% at 50% 48%, black 38%, transparent 74%)', transform: 'translateZ(30px)' }} />
        </motion.div>
      </motion.div>
    </div>
  )
}

// Moment 2: the fairness grid, green like GitHub's contribution graph; red squares were pushed back.
function Fairness() {
  const [fair, setFair] = useState(true)
  // Deployed model on the 3,489 newest PRs: share of merged PRs sent to "review later" (see "The deployed model" in the project notes).
  const newcomers = fair ? 6.2 : 42.9, others = 6.5
  return (
    <section className="relative isolate mx-auto max-w-6xl px-6 pt-32">
      <FloatingScale />
      <div className="grid gap-12 lg:grid-cols-[1fr_1.4fr] lg:items-center">
        <div>
          <h2 className={H2}>A first contribution looks like <span className="text-aurora">spam to a naive model</span></h2>
          <p className="mt-6 max-w-[34rem] text-lg leading-[1.6] text-ink2">
            No history in the project is the strongest sign that a pull request won't be merged, and every newcomer has none.
            Each square is a good pull request that was merged. The red ones would still have been sent to review later.
          </p>
          <button onClick={() => setFair(!fair)} role="switch" aria-checked={fair}
                  className="mt-8 inline-flex h-11 items-center gap-3 rounded-lg border border-linestrong bg-surface2 px-4 text-[15px] font-medium text-ink">
            <span className={`relative h-5 w-9 shrink-0 rounded-full transition-colors duration-150 ${fair ? 'bg-[var(--go)]' : 'bg-surface3'}`}>
              <span className="absolute left-0 top-0.5 h-4 w-4 rounded-full bg-white transition-transform duration-150" style={{ transform: `translateX(${fair ? 18 : 2}px)` }} />
            </span>
            {fair ? 'Newcomer-fair threshold on' : 'One threshold for everyone'}
          </button>
        </div>
        <GlowBorder inner="grid gap-8 p-8 sm:grid-cols-2">
          {[['First-time contributors', newcomers], ['Everyone else', others]].map(([label, v]) => (
            <div key={label}>
              <div className="flex items-baseline justify-between gap-4">
                <span className="text-[15px] text-ink2">{label}</span>
                <span className="tabular text-[30px] font-medium leading-none text-ink"><CountUp value={v} decimals={1} suffix="%" duration={0.6} /></span>
              </div>
              <div className="mt-6"><ContribGrid pushed={Math.round(v)} label={`${v} of every 100 good pull requests sent to review later`} /></div>
            </div>
          ))}
          <div className="flex flex-wrap gap-6 text-sm text-ink3 sm:col-span-2">
            <span className="inline-flex items-center gap-2"><span className="h-3 w-3 rounded-sm bg-[var(--go)]" /> Kept in the queue</span>
            <span className="inline-flex items-center gap-2"><span className="h-3 w-3 rounded-sm bg-[var(--raise)]" /> Sent to review later</span>
            <span>Deployed model, 3,489 newest pull requests</span>
          </div>
        </GlowBorder>
      </div>
    </section>
  )
}

const FEATURES = [
  [GitPullRequest, 'Analyze a pull request', 'Paste any public link to see the estimate, the reasons, and what the rule filters would do', 'analyze', 'Open the analyzer'],
  [Wand2, 'Get advice for the contributor', 'Each change they could make is re-scored by the same model, and only changes that help are suggested', 'analyze', 'Try it on a pull request'],
  [ListOrdered, 'Rank a whole repository', 'Order every open pull request from outside contributors and see who the fair threshold protects', 'queue', 'Rank a repository'],
  [Scale, 'Explore the trade-off', 'Move the two thresholds over real test predictions and watch who gets pushed back', 'lab', 'Open the model lab'],
  [BrainCircuit, 'Read it in plain words', 'Coach AI rewrites the model\'s reasons in plain English and never sees the pull request text', 'analyze', 'See an explanation'],
  [MessageCircleQuestion, 'Ask about the project', 'Questions are answered from the project notes, with the sections they came from', 'ask', 'Ask a question'],
]

function Features() {
  const calm = useCalm()
  return (
    <section className="mx-auto max-w-6xl px-6 pt-32">
      <h2 className={H2}>What you can <span className="text-aurora">do with it</span></h2>
      <div className="mt-12 grid gap-x-12 gap-y-10 border-t border-line pt-10 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map(([Icon, title, body, page, link], i) => (
          <motion.div key={title} className="group" initial={calm ? false : { opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-60px' }}
                      transition={{ delay: (i % 3) * 0.08, duration: 0.5, ease: EASE }}>
            <span className="grid h-10 w-10 place-items-center rounded-full border border-line bg-surface2 text-[var(--accent)] transition-[box-shadow,background-color] duration-300 group-hover:bg-[var(--lime)] group-hover:text-[#111113] group-hover:shadow-[0_0_26px_2px_rgba(217,238,80,0.55)]"><Icon size={18} strokeWidth={1.5} /></span>
            <h3 className="mt-4 text-[17px] font-medium text-ink">{title}</h3>
            <p className="mt-2 text-[15px] leading-[1.6] text-ink2">{body}</p>
            <a href={`#/${page}`} className="mt-3 inline-block text-[15px] text-ink underline decoration-[var(--line-strong)] underline-offset-4 transition-colors duration-150 hover:decoration-[var(--ink-3)]">{link}</a>
          </motion.div>
        ))}
      </div>
    </section>
  )
}

const COMMITS = [
  ['Collect 11,628 outside pull requests', 'From 49 GitHub projects, December 2024 to October 2026, using the AIDev dataset and the GitHub API'],
  ['Describe each one with 48 signals', 'Only what is known when a pull request opens, including the project\'s and the author\'s track record. Two data leaks found and removed'],
  ['Train nine models and test them on the future', 'Trained on the older 70%, tested on the newest 30%, tuned without ever touching the test set'],
  ['Audit who gets pushed back', 'Compare first-time contributors with everyone else, then give newcomers their own threshold'],
  ['Ship it with explanations', 'A model whose every score can be explained exactly, a GitHub Action and this site'],
]

function HowItWasBuilt() {
  const calm = useCalm()
  return (
    <section className="mx-auto max-w-6xl px-6 pt-32">
      <h2 className={H2}>How it was <span className="text-aurora">built</span></h2>
      <ol className="relative mt-12 max-w-3xl">
        <div className="absolute bottom-4 left-[11px] top-4 w-0.5 bg-linestrong" aria-hidden />
        {COMMITS.map(([title, body], i) => {
          const last = i === COMMITS.length - 1
          return (
            <motion.li key={title} initial={calm ? false : { opacity: 0, x: -12 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true, margin: '-60px' }}
                       transition={{ delay: i * 0.1, duration: 0.5, ease: EASE }} className="relative grid grid-cols-[24px_1fr] gap-6 pb-8 last:pb-0">
              <span className={`relative z-10 mt-0.5 grid h-6 w-6 place-items-center rounded-full border-2 bg-bg ${last ? 'border-[var(--accent)]' : 'border-linestrong'}`}>
                {last && <GitMerge size={12} strokeWidth={2} className="text-[var(--accent)]" />}
              </span>
              <div>
                <h3 className="text-[17px] font-medium text-ink">{title}</h3>
                <p className="mt-1 text-[15px] leading-[1.6] text-ink2">{body}</p>
              </div>
            </motion.li>
          )
        })}
      </ol>
    </section>
  )
}

function MergeBox() {
  return (
    <section className="mx-auto max-w-6xl px-6 pb-4 pt-32">
      <div className="glass ring-glow flex flex-col gap-6 rounded-2xl p-8 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex gap-4">
          <CheckCircle2 size={24} strokeWidth={1.5} className="mt-0.5 shrink-0 text-[var(--good)]" />
          <div>
            <h2 className="font-display text-2xl font-medium text-ink">Ready to <span className="text-aurora">try it</span></h2>
            <p className="mt-1 text-[15px] text-ink2">Paste any public pull request, or rank a whole repository's open queue</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <Button onClick={() => go('analyze')}>Analyze a pull request</Button>
          <Button variant="ghost" onClick={() => go('queue')}>Rank a repository</Button>
        </div>
      </div>
    </section>
  )
}

export default function Home({ health }) {
  return (
    <>
      <Hero media={health?.media} />
      <Reveal><Explainer /></Reveal>
      <Reveal><Results /></Reveal>
      <Reveal><Fairness /></Reveal>
      <Reveal><Features /></Reveal>
      <Reveal><HowItWasBuilt /></Reveal>
      <Reveal><MergeBox /></Reveal>
    </>
  )
}
