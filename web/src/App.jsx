import { lazy, Suspense, useContext, useEffect, useState } from 'react'
import { AnimatePresence, motion, MotionConfig } from 'motion/react'
import { Menu, Moon, Pause, Play, Sun, X } from 'lucide-react'
import { api } from './api'
import { applyTheme, getStoredTheme } from './theme'
import { MotionContext, useMotionState } from './motionPref'
import Logo from './components/Logo'
import { Button } from './components/ui'
import { GITHUB, GithubMark, LINKEDIN, LinkedinMark, REPO } from './components/Social'
import Home from './pages/Home'
import Analyze from './pages/Analyze'
import Queue from './pages/Queue'
import Ask from './pages/Ask'
import About from './pages/About'

const Lab = lazy(() => import('./pages/Lab'))  // charts load only when needed

const PAGES = [
  ['home', 'Home', Home],
  ['analyze', 'Analyze', Analyze],
  ['queue', 'Repo queue', Queue],
  ['lab', 'Model lab', Lab],
  ['ask', 'Ask', Ask],
  ['about', 'How it works', About],
]

// Tiny hash router: #/page?key=value
function parseHash() {
  const [path, query = ''] = window.location.hash.replace(/^#\/?/, '').split('?')
  return { page: PAGES.some((p) => p[0] === path) ? path : 'home', params: Object.fromEntries(new URLSearchParams(query)) }
}

export function go(page, params = {}) {
  const q = new URLSearchParams(params).toString()
  window.location.hash = `/${page}${q ? `?${q}` : ''}`
}

function ThemeToggle() {
  const [theme, set] = useState(getStoredTheme)
  useEffect(() => { applyTheme(theme) }, [theme])
  return (
    <button onClick={() => set(theme === 'dark' ? 'light' : 'dark')} className="grid h-9 w-9 place-items-center rounded-md text-ink3 transition-colors duration-150 hover:bg-surface2 hover:text-ink"
            aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}>
      {theme === 'dark' ? <Sun size={18} strokeWidth={1.5} /> : <Moon size={18} strokeWidth={1.5} />}
    </button>
  )
}

function MotionToggle() {
  const { motionOn, setMotionOn } = useContext(MotionContext)
  return (
    <button onClick={() => setMotionOn(!motionOn)} className="grid h-9 w-9 place-items-center rounded-md text-ink3 transition-colors duration-150 hover:bg-surface2 hover:text-ink"
            aria-label={motionOn ? 'Turn animations off' : 'Turn animations on'} title={motionOn ? 'Animations: on' : 'Animations: off'} aria-pressed={motionOn}>
      {motionOn ? <Pause size={18} strokeWidth={1.5} /> : <Play size={18} strokeWidth={1.5} />}
    </button>
  )
}

function Nav({ page, health }) {
  const [open, setOpen] = useState(false)
  useEffect(() => setOpen(false), [page])
  const links = PAGES.filter(([id]) => id !== 'home')
  return (
    <header className="nav-blur sticky top-0 z-30">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-2 px-6">
        <a href="#/" className="flex items-center gap-2 pr-4 text-base font-medium text-ink">
          <Logo size={24} media={health?.media} /> Fair PR Triage
        </a>
        <nav className="hidden flex-1 items-center gap-1 md:flex">
          {links.map(([id, label]) => (
            <a key={id} href={`#/${id}`}
               className={`flex h-8 items-center rounded-md px-3 text-sm transition-colors duration-150 ${page === id ? 'bg-surface2 text-ink' : 'text-ink2 hover:text-ink'}`}>
              {label}
            </a>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-1">
          <a href={REPO} target="_blank" rel="noreferrer" className="hidden h-9 w-9 place-items-center rounded-full text-ink2 transition-colors duration-150 hover:bg-surface2 hover:text-[var(--lime)] sm:grid" aria-label="Fair PR Triage on GitHub" title="Source on GitHub">
            <GithubMark size={18} />
          </a>
          <a href={LINKEDIN} target="_blank" rel="noreferrer" className="hidden h-9 w-9 place-items-center rounded-full text-ink2 transition-colors duration-150 hover:bg-surface2 hover:text-[var(--lime)] sm:grid" aria-label="Maintainer on LinkedIn" title="Malik Muhammad Ahmad on LinkedIn">
            <LinkedinMark size={17} />
          </a>
          <MotionToggle />
          <ThemeToggle />
          <Button href="#/analyze" size="sm" className="ml-2 hidden sm:inline-flex">Analyze a PR</Button>
          <button className="grid h-9 w-9 place-items-center rounded-md text-ink2 md:hidden" onClick={() => setOpen(!open)} aria-label="Menu" aria-expanded={open}>
            {open ? <X size={18} strokeWidth={1.5} /> : <Menu size={18} strokeWidth={1.5} />}
          </button>
        </div>
      </div>
      <AnimatePresence>
        {open && (
          <motion.nav initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                      className="mx-auto grid max-w-6xl gap-1 px-6 pb-4 md:hidden">
            {links.map(([id, label]) => <a key={id} href={`#/${id}`} className={`flex h-9 items-center rounded-md px-3 text-sm ${page === id ? 'bg-surface2 text-ink' : 'text-ink2'}`}>{label}</a>)}
          </motion.nav>
        )}
      </AnimatePresence>
    </header>
  )
}

export default function App() {
  const [route, setRoute] = useState(parseHash)
  const [health, setHealth] = useState(null)
  useEffect(() => {
    const on = () => { setRoute(parseHash()); window.scrollTo({ top: 0 }) }
    window.addEventListener('hashchange', on)
    api.health().then(setHealth).catch(() => setHealth(null))
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const Page = PAGES.find((p) => p[0] === route.page)[2]
  const motionState = useMotionState()

  return (
    <MotionContext.Provider value={motionState}>
    <MotionConfig reducedMotion={motionState.motionOn ? 'never' : 'always'}>
    <div className="min-h-screen">
      <div className="backdrop" aria-hidden />
      <Nav page={route.page} health={health} />
      <AnimatePresence mode="wait">
        <motion.main key={route.page} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                     transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                     className={route.page === 'home' ? '' : 'mx-auto max-w-6xl px-6 py-12'}>
          <Suspense fallback={<p className="px-4 py-10 text-sm text-ink3">Loading…</p>}>
            <Page params={route.params} health={health} />
          </Suspense>
        </motion.main>
      </AnimatePresence>
      <footer className="mx-auto max-w-6xl px-6 pb-12 pt-16">
        <div className="grid gap-10 border-t border-line pt-12 md:grid-cols-[1.3fr_1fr_1fr_1.4fr]">
          <div>
            <div className="flex items-center gap-2 text-base font-medium text-ink"><Logo size={26} media={health?.media} /> Fair PR Triage</div>
            <p className="mt-4 max-w-xs text-sm leading-[1.6] text-ink3">Open-source pull request triage that explains every score and keeps first-time contributors in the queue. It never closes anything.</p>
            <div className="mt-5 flex gap-2">
              <a href={REPO} target="_blank" rel="noreferrer" aria-label="GitHub" className="grid h-10 w-10 place-items-center rounded-full border border-line text-ink2 transition-colors hover:border-[var(--lime)] hover:text-[var(--lime)]"><GithubMark size={18} /></a>
              <a href={LINKEDIN} target="_blank" rel="noreferrer" aria-label="LinkedIn" className="grid h-10 w-10 place-items-center rounded-full border border-line text-ink2 transition-colors hover:border-[var(--lime)] hover:text-[var(--lime)]"><LinkedinMark size={17} /></a>
            </div>
          </div>
          <nav className="text-sm">
            <div className="font-medium text-ink">Product</div>
            <ul className="mt-4 space-y-3 text-ink3">
              {PAGES.filter(([id]) => id !== 'home').map(([id, label]) => <li key={id}><a href={`#/${id}`} className="transition-colors hover:text-[var(--lime)]">{label}</a></li>)}
            </ul>
          </nav>
          <nav className="text-sm">
            <div className="font-medium text-ink">Project</div>
            <ul className="mt-4 space-y-3 text-ink3">
              <li><a href={REPO} target="_blank" rel="noreferrer" className="transition-colors hover:text-[var(--lime)]">Source code</a></li>
              <li><a href={`${REPO}/blob/main/CONTRIBUTING.md`} target="_blank" rel="noreferrer" className="transition-colors hover:text-[var(--lime)]">Contributing</a></li>
              <li><a href={`${REPO}/issues`} target="_blank" rel="noreferrer" className="transition-colors hover:text-[var(--lime)]">Report an issue</a></li>
              <li><a href={`${REPO}/blob/main/LICENSE`} target="_blank" rel="noreferrer" className="transition-colors hover:text-[var(--lime)]">MIT licence</a></li>
            </ul>
          </nav>
          <div className="rounded-3xl border border-line bg-surface p-6">
            <div className="text-sm text-ink3">Maintained by</div>
            <div className="mt-3 flex items-center gap-3">
              <img src={`${GITHUB}.png?size=96`} alt="" width="48" height="48" className="h-12 w-12 rounded-full border border-line bg-surface2" />
              <div>
                <div className="font-medium text-ink">Malik Muhammad Ahmad</div>
                <div className="text-sm text-ink3">@muhammad-ahmad-io</div>
                <a href="mailto:malik.mahmad.official@gmail.com" className="text-sm text-ink3 transition-colors hover:text-[var(--lime)]">malik.mahmad.official@gmail.com</a>
              </div>
            </div>
            <div className="mt-5 flex flex-wrap gap-2">
              <a href={GITHUB} target="_blank" rel="noreferrer" className="inline-flex h-9 items-center gap-2 rounded-full bg-[var(--lime)] px-4 text-sm font-semibold text-[#111113] transition-shadow hover:shadow-[0_0_26px_2px_rgba(217,238,80,0.55)]"><GithubMark size={15} /> Follow</a>
              <a href={LINKEDIN} target="_blank" rel="noreferrer" className="inline-flex h-9 items-center gap-2 rounded-full border border-line px-4 text-sm text-ink2 transition-colors hover:border-[var(--lime)] hover:text-ink"><LinkedinMark size={14} /> Connect</a>
            </div>
          </div>
        </div>
        <div className="mt-12 flex flex-col gap-2 border-t border-line pt-6 text-xs text-ink3 sm:flex-row sm:justify-between">
          <p>
            Model: {health?.model ?? '…'} trained on {health ? health.n_train.toLocaleString() : '…'} outside pull requests from {health?.n_repos ?? '…'} repositories.{' '}
            {health?.ai ? `AI explanations by Coach AI, grounded in the model's numbers.` : 'Explanations are built in (no AI key on this server).'}
          </p>
          <p>A score orders a queue. It is never a verdict on a person.</p>
        </div>
      </footer>
    </div>
    </MotionConfig>
    </MotionContext.Provider>
  )
}
