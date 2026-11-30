import { useState, useEffect, ReactNode } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { LayoutDashboard, MessageSquareText, Network, FileText, Users, Target, Scale, Workflow, BarChart3, Settings as Cog, LogOut, Radio, ArrowRight, Eye, EyeOff, Sparkles, ShieldCheck, Orbit, Mail, LockKeyhole, UserRound, LoaderCircle, CircleHelp } from 'lucide-react'
import { api, getToken, getUser, setSession, clearSession } from './lib/api'
import { LiveProvider, useLive } from './lib/live'
import { Badge, ErrorBox, useFetch } from './components/ui'
import Overview from './pages/Overview'
import Copilot from './pages/Copilot'
import CommandCenter from './pages/CommandCenter'
import Documents from './pages/Documents'
import Candidates from './pages/Candidates'
import Matching from './pages/Matching'
import Decision from './pages/Decision'
import Automation from './pages/Automation'
import Analytics from './pages/Analytics'
import SettingsPage from './pages/Settings'

const NAV = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard, el: Overview },
  { id: 'copilot', label: 'AI Copilot', icon: MessageSquareText, el: Copilot },
  { id: 'agents', label: 'Agent Command Center', icon: Network, el: CommandCenter },
  { id: 'documents', label: 'Document Intelligence', icon: FileText, el: Documents, staff: true },
  { id: 'candidates', label: 'Candidate Intelligence', icon: Users, el: Candidates, staff: true },
  { id: 'matching', label: 'Opportunity Matching', icon: Target, el: Matching, staff: true },
  { id: 'decision', label: 'Decision Engine', icon: Scale, el: Decision, staff: true },
  { id: 'workflow', label: 'Workflow Automation', icon: Workflow, el: Automation, staff: true },
  { id: 'analytics', label: 'Analytics and Reports', icon: BarChart3, el: Analytics, staff: true },
  { id: 'settings', label: 'Settings', icon: Cog, el: SettingsPage },
]

function Login({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<'login' | 'signup' | 'reset'>('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [err, setErr] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (event?: React.FormEvent) => {
    event?.preventDefault(); setBusy(true); setErr(''); setNotice('')
    try {
      if (mode === 'reset') { await api.post('/api/auth/reset-password', { email, password }); setNotice('Password updated. You can sign in now.'); setMode('login'); setPassword(''); return }
      const r = await api.post(mode === 'signup' ? '/api/auth/register' : '/api/auth/login', mode === 'signup' ? { name, email, password } : { email, password })
      setSession(r.token, r.user); onDone()
    }
    catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  return (
    <main className="auth-shell min-h-full">
      <div className="auth-grid-glow" aria-hidden="true" />
      <section className="auth-visual">
        <div className="auth-noise" />
        <header className="auth-brand"><span className="brand-mark"><Orbit size={21} /></span><span>NEXUS<span className="brand-ai">.AI</span></span><span className="brand-divider" /><span className="brand-caption">INTELLIGENCE PLATFORM</span></header>
        <div className="visual-core" aria-hidden="true"><div className="core-orbit orbit-one"/><div className="core-orbit orbit-two"/><div className="core-orbit orbit-three"/><div className="core-center"><Sparkles size={30}/></div><span className="core-node node-a"/><span className="core-node node-b"/><span className="core-node node-c"/><span className="core-node node-d"/></div>
        <div className="visual-copy"><div className="eyebrow"><span className="live-dot"/> HUMAN-CENTERED INTELLIGENCE</div><h1>Clarity for every<br/><span>next decision.</span></h1><p>Seven specialist agents turn workforce data into explainable insight—with people firmly in control.</p>
          <div className="trust-row"><div className="trust-icon"><ShieldCheck size={17}/></div><div><b>Decisions stay human</b><span>Transparent. Reviewed. Accountable.</span></div></div></div>
        <footer className="visual-footer"><span>© 2026 NEXUS AI</span><span>DECISION SUPPORT, WITH HUMAN OVERSIGHT</span></footer>
      </section>
      <section className="auth-panel"><div className="auth-panel-inner">
        <div className="mobile-brand"><span className="brand-mark"><Orbit size={20}/></span>NEXUS<span className="brand-ai">.AI</span></div>
        <div className="form-topline"><span className="form-kicker">{mode === 'login' ? 'YOUR WORKSPACE AWAITS' : mode === 'signup' ? 'CREATE YOUR ACCOUNT' : 'ACCOUNT RECOVERY'}</span><span className="secure-label"><LockKeyhole size={12}/> SECURE ACCESS</span></div>
        <h2>{mode === 'login' ? 'Welcome back' : mode === 'signup' ? 'Join NEXUS AI' : 'Reset password'}</h2><p className="form-subtitle">{mode === 'login' ? 'Sign in to continue to your intelligence workspace.' : mode === 'signup' ? 'Create a student account to explore the platform.' : 'Enter your account email and choose a new password.'}</p>
        {err && <div className="auth-alert" role="alert">{err}</div>}{notice && <div className="auth-notice" role="status">{notice}</div>}
        <form className="auth-form" onSubmit={submit}>
          {mode === 'signup' && <label className="auth-label">Full name<div className="auth-input-wrap"><UserRound size={17}/><input autoComplete="name" placeholder="Your name" value={name} onChange={e => setName(e.target.value)} required minLength={2}/></div></label>}
          <label className="auth-label">Email address<div className="auth-input-wrap"><Mail size={17}/><input type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={e => setEmail(e.target.value)} required/></div></label>
          {mode !== 'reset' && <label className="auth-label">Password<div className="auth-input-wrap"><LockKeyhole size={17}/><input type={showPassword ? 'text' : 'password'} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} placeholder={mode === 'login' ? 'Enter your password' : 'At least 8 characters'} value={password} onChange={e => setPassword(e.target.value)} required minLength={mode === 'login' ? 1 : 8}/><button className="reveal-password" type="button" aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff size={17}/> : <Eye size={17}/>}</button></div></label>}
          {mode === 'reset' && <label className="auth-label">New password<div className="auth-input-wrap"><LockKeyhole size={17}/><input type={showPassword ? 'text' : 'password'} autoComplete="new-password" placeholder="At least 8 characters" value={password} onChange={e => setPassword(e.target.value)} required minLength={8}/><button className="reveal-password" type="button" aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff size={17}/> : <Eye size={17}/>}</button></div></label>}
          {mode === 'login' && <button className="forgot-link" type="button" onClick={() => { setErr(''); setNotice(''); setPassword(''); setMode('reset') }}>Forgot password?</button>}
          <button className="auth-submit" disabled={busy} type="submit">{busy ? <><LoaderCircle size={17} className="spin"/> Please wait</> : <>{mode === 'login' ? 'Sign in to workspace' : mode === 'signup' ? 'Create account' : 'Update password'}<ArrowRight size={17}/></>}</button>
        </form>
        {mode === 'login' ? <div className="auth-switch">New to NEXUS? <button onClick={() => { setErr(''); setNotice(''); setPassword(''); setMode('signup') }}>Create an account</button></div> : <div className="auth-switch">Already have an account? <button onClick={() => { setErr(''); setNotice(''); setMode('login') }}>Sign in</button></div>}
        <div className="demo-card"><div className="demo-card-icon"><CircleHelp size={17}/></div><div><b>Exploring the demo?</b><p>Use <strong>coordinator@nexus.local</strong> with password <strong>Nexus@2026</strong>.</p><button type="button" onClick={() => { setEmail('coordinator@nexus.local'); setPassword('Nexus@2026'); setMode('login') }}>Fill demo credentials <ArrowRight size={13}/></button></div></div>
        <div className="auth-legal"><ShieldCheck size={14}/> Protected workspace <span/> Your data stays under your organization’s control</div>
      </div></section>
    </main>)
}

function Shell({ onLogout }: { onLogout: () => void }) {
  const user = getUser()
  const [page, setPage] = useState(location.hash.slice(1) || 'overview')
  const { connected } = useLive()
  const { data: health } = useFetch(() => api.get('/api/health'), [], 15000)
  useEffect(() => { const h = () => setPage(location.hash.slice(1) || 'overview'); window.addEventListener('hashchange', h); return () => window.removeEventListener('hashchange', h) }, [])
  const items = NAV.filter(n => !n.staff || user.role !== 'student')
  const cur = items.find(n => n.id === page) || items[0]
  const go = (id: string) => { location.hash = id }
  const El = cur.el as (p: { go: (id: string) => void }) => ReactNode
  return (
    <div className="app-shell flex h-full">
      <aside className="app-sidebar shrink-0 bg-navy-900 text-white flex flex-col p-4 gap-1 overflow-auto">
        <div className="font-display text-xl font-semibold px-2 pb-5">NEXUS AI</div>
        {items.map(n => { const Icon = n.icon; const on = n.id === cur.id; return (
          <button key={n.id} onClick={() => go(n.id)} aria-current={on ? 'page' : undefined}
            className={`flex items-center gap-3 rounded-lg px-3 py-3 text-sm text-left transition ${on ? 'glass text-white font-semibold' : 'text-white/70 hover:text-white hover:bg-white/5'}`}>
            <Icon className="h-[18px] w-[18px] shrink-0" />{n.label}</button>) })}
        <div className="mt-auto space-y-3 pt-5 text-sm text-white/70">
          <div className="flex items-center gap-2"><Radio className={`h-4 w-4 ${connected ? 'text-emerald-400' : 'text-red-400'}`} />{connected ? 'Live event connected' : 'Reconnecting...'}</div>
          <div>{health ? (health.llm_mode === 'llm' ? 'Claude LLM connected' : 'Demo mode: no LLM key') : 'Checking services...'}</div>
          <div className="truncate text-xs">{user.email} <Badge tone="violet">{user.role}</Badge></div>
          <button className="flex items-center gap-2 hover:text-white" onClick={onLogout}><LogOut className="h-4 w-4" />Sign out</button>
        </div>
      </aside>
      <main className="flex-1 overflow-auto bg-white">
        <AnimatePresence mode="wait">
          <motion.div key={cur.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }} className="page-content p-7 lg:p-10 max-w-[1680px] mx-auto">
            <El go={go} />
          </motion.div>
        </AnimatePresence>
      </main>
    </div>)
}

export default function App() {
  const [authed, setAuthed] = useState(!!getToken())
  if (!authed) return <Login onDone={() => setAuthed(true)} />
  return <LiveProvider><Shell onLogout={() => { clearSession(); setAuthed(false) }} /></LiveProvider>
}
