import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Spinner, stateTone, bandTone, AGENT_LABEL, fmtTime, Bar } from './ui'
import { CheckCircle2, AlertTriangle, XCircle, CircleDashed } from 'lucide-react'

export function useRun(runId?: string) {
  const [run, setRun] = useState<any>(null)
  useEffect(() => {
    if (!runId) return
    let alive = true, t: any
    const tick = async () => {
      try {
        const r = await api.get('/api/runs/' + runId)
        if (!alive) return
        setRun(r)
        if (!['completed', 'failed', 'partial', 'needs_input'].includes(r.status)) t = setTimeout(tick, 800)
      } catch { if (alive) t = setTimeout(tick, 2000) }
    }
    tick()
    return () => { alive = false; clearTimeout(t) }
  }, [runId])
  return run
}

const StepIcon = ({ s }: { s: string }) => s === 'done' ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : s === 'failed' ? <XCircle className="h-4 w-4 text-red-600" /> :
  s === 'running' ? <Spinner /> : <CircleDashed className="h-4 w-4 text-navy-700/50" />

export function Plan({ run }: { run: any }) {
  return (
    <ol className="space-y-1.5">
      {run.plan.map((s: any) => (
        <li key={s.id} className="flex items-start gap-2 text-sm">
          <span className="mt-0.5"><StepIcon s={s.status} /></span>
          <span><b>{AGENT_LABEL[s.agent]}</b> <span className="text-navy-700">{s.title}</span>
            {s.attempts > 1 && <Badge tone="amber">{s.attempts} attempts</Badge>}</span>
        </li>))}
    </ol>)
}

export function Trace({ events, limit = 40 }: { events: any[]; limit?: number }) {
  const rows = events.filter(e => ['message', 'tool_call', 'reflection', 'validation', 'error', 'approval', 'plan'].includes(e.type)).slice(-limit)
  return (
    <div className="space-y-1 max-h-72 overflow-auto text-xs font-mono">
      {rows.map(e => (
        <div key={e.id} className={e.level === 'error' ? 'text-red-700' : e.level === 'warn' ? 'text-amber-700' : 'text-navy-800'}>
          <span className="text-navy-700/60">{fmtTime(e.ts)}</span> {e.type === 'message' ? <><b>{AGENT_LABEL[e.agent] || e.agent}</b> → <b>{AGENT_LABEL[e.to] || e.to}</b>: </> : <><b>[{e.type}]</b> {e.agent ? AGENT_LABEL[e.agent] + ': ' : ''}</>}{e.summary}
        </div>))}
    </div>)
}

export function Result({ run }: { run: any }) {
  const f = run.final
  if (!f) return null
  return (
    <div className="space-y-4">
      <div>
        <div className="flex items-center gap-2 flex-wrap"><h3 className="font-semibold">{f.headline}</h3>
          {f.summary_source && <Badge tone={f.summary_source === 'llm' ? 'violet' : 'gray'}>summary: {f.summary_source}</Badge>}
          {f.qa && <Badge tone={stateTone(f.qa.verdict)}>QA {f.qa.verdict}</Badge>}</div>
        <p className="text-sm mt-1 text-navy-800">{f.summary}</p>
      </div>
      {f.shortlist?.length > 0 && (
        <div className="overflow-auto rounded-lg border border-navy-100"><table className="w-full"><thead><tr><th>#</th><th>Candidate</th><th>Score</th><th>Confidence</th><th>Why</th><th>Open questions</th></tr></thead><tbody>
          {f.shortlist.map((c: any, i: number) => (
            <tr key={c.candidate_id}><td>{i + 1}</td><td className="font-semibold">{c.name}<div><Badge tone={bandTone(c.band)}>{c.band}</Badge></div></td><td>{c.score}</td><td className="w-28"><Bar pct={c.confidence * 100} /><span className="text-xs">{c.confidence}</span></td>
              <td className="text-xs">{c.strengths.slice(0, 2).join('; ')}</td><td className="text-xs text-navy-700">{[...c.gaps, ...c.uncertainty].slice(0, 2).join('; ') || '-'}</td></tr>))}
        </tbody></table></div>)}
      {f.skill_gaps?.length > 0 && (
        <div><div className="text-sm font-semibold mb-1">Cohort skill gaps</div><div className="grid sm:grid-cols-2 gap-x-6 gap-y-1">
          {f.skill_gaps.map((g: any) => <div key={g.skill} className="text-xs"><div className="flex justify-between"><span>{g.skill}</span><span>{g.pct_missing}% missing</span></div><Bar pct={g.pct_missing} tone="violet" /></div>)}</div></div>)}
      {f.training?.cohort_programmes?.length > 0 && (
        <div><div className="text-sm font-semibold mb-1">Recommended training</div><ul className="text-sm list-disc pl-5">
          {f.training.cohort_programmes.map((t: any) => <li key={t.skill}><b>{t.title}</b> ({t.weeks} wk) <span className="text-navy-700">{t.reason}</span></li>)}</ul></div>)}
      {f.assumptions?.length > 0 && <div className="text-xs text-navy-700"><b>Assumptions (not verified facts):</b> {f.assumptions.join(' ')}</div>}
      {f.evidence?.length > 0 && (
        <details className="text-xs"><summary className="cursor-pointer font-semibold">Evidence and sources ({f.evidence.length})</summary>
          <ul className="mt-1 space-y-1">{f.evidence.map((e: any, i: number) => <li key={i}><Badge tone={e.verification === 'internal-curated' ? 'green' : 'gray'}>{e.verification}</Badge> <b>{e.source}</b> ({e.date}) - {e.text.slice(0, 160)}...</li>)}</ul></details>)}
      {f.approval_ids?.length > 0 && <div className="rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-sm">{f.approval_ids.length} action(s) are waiting for human approval in <b>Workflow Automation</b>. Nothing has been sent.</div>}
    </div>)
}

export function RunPanel({ runId, compact }: { runId: string; compact?: boolean }) {
  const run = useRun(runId)
  if (!run) return <Spinner label="Starting agents..." />
  const running = !['completed', 'failed', 'partial', 'needs_input'].includes(run.status)
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2"><Badge tone={stateTone(run.status === 'completed' ? 'completed' : running ? 'active' : 'failed')}>{run.status}</Badge>
        <span className="text-xs text-navy-700">{run.intent} · {run.mode === 'llm' ? 'LLM mode' : 'demo mode (rule-based, no LLM key)'}</span></div>
      {run.plan?.length > 0 && <Card className="p-3"><div className="text-xs font-semibold mb-2">Execution plan</div><Plan run={run} /></Card>}
      {!compact && run.events && <details open={running}><summary className="text-xs font-semibold cursor-pointer">Agent communication trace</summary><Trace events={run.events} /></details>}
      {run.status === 'failed' && <div className="text-sm text-red-700">{run.error}</div>}
      {run.status === 'needs_input' && <div className="text-sm text-amber-800">{run.error}. Add a job description in Opportunity Matching and try again.</div>}
      {run.final && run.status !== 'needs_input' && <Result run={run} />}
    </div>)
}
