import { ReactNode, useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'

export const Spinner = ({ label }: { label?: string }) => <span className="inline-flex items-center gap-2 text-sm text-navy-700"><Loader2 className="h-4 w-4 animate-spin" />{label}</span>
export const Card = ({ children, className = '' }: { children: ReactNode; className?: string }) => <div className={`card ${className}`}>{children}</div>
export const PageHeader = ({ title, sub, right }: { title: string; sub?: string; right?: ReactNode }) => (
  <div className="flex flex-wrap items-end justify-between gap-4 mb-8">
    <div><h1 className="text-3xl font-semibold tracking-tight">{title}</h1>{sub && <p className="text-base text-navy-700 mt-2 max-w-4xl leading-relaxed">{sub}</p>}</div>{right}
  </div>)
export const Stat = ({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) => (
  <Card className="p-4"><div className="text-xs text-navy-700">{label}</div><div className="font-display text-3xl font-semibold mt-1">{value}</div>{hint && <div className="text-xs text-navy-700 mt-1">{hint}</div>}</Card>)
const tones: Record<string, string> = {
  blue: 'bg-electric-100 text-electric-600', violet: 'bg-violet-100 text-violet', green: 'bg-emerald-100 text-emerald-700',
  amber: 'bg-amber-100 text-amber-800', red: 'bg-red-100 text-red-700', gray: 'bg-navy-100 text-navy-700' }
export const Badge = ({ children, tone = 'gray' }: { children: ReactNode; tone?: string }) => <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-semibold ${tones[tone] || tones.gray}`}>{children}</span>
export const bandTone = (b: string) => (b === 'strong' ? 'green' : b === 'potential' ? 'blue' : 'amber')
export const stateTone = (s: string) => ({ active: 'blue', completed: 'green', failed: 'red', idle: 'gray', done: 'green', running: 'blue', pending: 'gray', pass: 'green', warn: 'amber', fail: 'red' } as any)[s] || 'gray'
export const Empty = ({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) => (
  <div className="text-center py-10 px-4"><div className="font-semibold">{title}</div>{hint && <p className="text-sm text-navy-700 mt-1">{hint}</p>}{action && <div className="mt-3">{action}</div>}</div>)
export const ErrorBox = ({ msg }: { msg: string }) => <div role="alert" className="rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm px-3 py-2">{msg}</div>
export const Bar = ({ pct, tone = 'electric' }: { pct: number; tone?: string }) => (
  <div className="h-2 w-full rounded bg-navy-100"><div className={`h-2 rounded ${tone === 'violet' ? 'bg-violet' : tone === 'amber' ? 'bg-amber-500' : 'bg-electric'}`} style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} /></div>)

export function useFetch<T = any>(fn: () => Promise<T>, deps: any[] = [], pollMs = 0) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    let alive = true
    const run = () => fn().then(d => { if (alive) { setData(d); setError('') } }).catch(e => alive && setError(e.message)).finally(() => alive && setLoading(false))
    run()
    const t = pollMs ? setInterval(run, pollMs) : undefined
    return () => { alive = false; if (t) clearInterval(t) }
  }, [...deps, tick])
  return { data, error, loading, reload: () => setTick(x => x + 1) }
}

export const fmtTime = (ts: number) => new Date(ts * 1000).toLocaleTimeString()
export const AGENT_LABEL: Record<string, string> = { orchestrator: 'Orchestrator', data: 'Data Intelligence', skills: 'Skill Intelligence', research: 'Research', matching: 'Opportunity Matching', reasoning: 'Reasoning', automation: 'Automation', qa: 'Quality Assurance', human: 'Human reviewer' }
