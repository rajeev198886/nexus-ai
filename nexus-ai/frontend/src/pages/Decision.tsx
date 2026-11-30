import { useEffect, useState } from 'react'
import { Bar as RBar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../lib/api'
import { Badge, Bar, Card, Empty, ErrorBox, PageHeader, Spinner, stateTone, useFetch } from '../components/ui'

export default function Decision() {
  const { data: runs, error } = useFetch(() => api.get('/api/runs'), [], 5000)
  const [run, setRun] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [detailError, setDetailError] = useState('')
  useEffect(() => {
    if (!runs) return
    const done = runs.filter((r: any) => r.status === 'completed' && ['full_analysis', 'readiness_report', 'match_role'].includes(r.intent))
    if (!done.length) { setRun(null); setLoading(false); return }
    setLoading(true); setDetailError('')
    api.get('/api/runs/' + done[0].id).then(setRun).catch((e: any) => setDetailError(e.message)).finally(() => setLoading(false))
  }, [runs])
  if (loading && !error) return <Spinner label="Loading latest decision..." />
  if (error || detailError) return <><PageHeader title="Decision Engine" sub="Review completed decision-support workflows and their evidence." /><ErrorBox msg={error || detailError} /></>
  const f = run?.final
  if (!f?.shortlist) return <><PageHeader title="Decision Engine" /><Card><Empty title="No decision yet" hint="Run a full analysis in Workflow Automation or ask the Copilot to compare candidates." /></Card></>
  const chosen = f.scenarios.find((s: any) => s.label === f.chosen)
  return (
    <>
      <PageHeader title="Decision Engine" sub={`Latest recommendation for "${f.job}". The agents compared three shortlist strategies, reviewed their own output and passed it through independent validation.`} />
      <div className="grid lg:grid-cols-3 gap-4">
        <Card className="p-4 lg:col-span-2"><div className="font-semibold text-sm mb-2">Alternatives compared (composite = score 50%, evidence 30%, completeness 20%)</div>
          <div className="h-52"><ResponsiveContainer><BarChart data={f.scenarios}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="label" fontSize={11} /><YAxis domain={[0, 1]} fontSize={11} /><Tooltip /><RBar dataKey="composite" fill="#7c3aed" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div>
          <table className="w-full mt-2"><thead><tr><th>Strategy</th><th>Avg score</th><th>Evidence ratio</th><th>Completeness</th><th>Full match</th><th>Overlap with balanced</th></tr></thead><tbody>
            {f.scenarios.map((s: any) => <tr key={s.id} className={s.label === f.chosen ? 'bg-electric-100/50' : ''}><td className="font-semibold">{s.label} {s.label === f.chosen && <Badge tone="blue">chosen</Badge>}</td><td>{s.avg_score}</td><td>{s.avg_evidence_ratio}</td><td>{s.avg_completeness}</td><td>{s.fully_matching}</td><td>{s.overlap_with_balanced}</td></tr>)}</tbody></table></Card>
        <Card className="p-4 space-y-3"><div className="font-semibold text-sm">Why this recommendation</div>
          <p className="text-sm">{f.rationale}</p>{chosen && <div className="text-xs text-navy-700">Chosen strategy: {chosen.label}</div>}
          <div className="text-xs">Mean confidence <b>{f.confidence}</b></div><Bar pct={f.confidence * 100} />
          <div className="text-xs text-navy-700">{f.policy}</div>
          {f.reflection?.revisions?.length > 0 && <div className="text-xs"><b>Self-review revisions:</b><ul className="list-disc pl-4">{f.reflection.revisions.map((r: string, i: number) => <li key={i}>{r}</li>)}</ul></div>}
          {f.reflection && !f.reflection.revisions?.length && <div className="text-xs text-emerald-700">Self-review found nothing to revise.</div>}</Card>
      </div>
      <Card className="mt-4 overflow-auto"><div className="p-3 font-semibold text-sm">Shortlist for human review</div>
        <table className="w-full"><thead><tr><th>#</th><th>Candidate</th><th>Score</th><th>Confidence</th><th>Evidence for matched skills</th><th>Uncertainty</th></tr></thead><tbody>
          {f.shortlist.map((c: any, i: number) => <tr key={c.candidate_id}><td>{i + 1}</td><td className="font-semibold">{c.name}</td><td>{c.score}</td><td className="w-32"><Bar pct={c.confidence * 100} /><span className="text-xs">{c.confidence}</span></td>
            <td className="text-xs">{Object.entries(run.results.reasoning.shortlist.find((x: any) => x.candidate_id === c.candidate_id).evidence).map(([s, ev]: any) => <div key={s}><b>{s}</b>: {ev[0] || 'listed only'}</div>)}</td>
            <td className="text-xs text-navy-700">{c.uncertainty.join('; ') || 'None noted'}</td></tr>)}</tbody></table></Card>
      <Card className="mt-4 p-4"><div className="font-semibold text-sm mb-2">Quality assurance checks <Badge tone={stateTone(f.qa.verdict)}>{f.qa.verdict}</Badge></div>
        <div className="grid md:grid-cols-2 gap-2">{f.qa.checks.map((c: any) => <div key={c.name} className="text-sm flex gap-2"><Badge tone={stateTone(c.status)}>{c.status}</Badge><span><b>{c.name}.</b> <span className="text-navy-700">{c.detail}</span></span></div>)}</div></Card>
    </>)
}
