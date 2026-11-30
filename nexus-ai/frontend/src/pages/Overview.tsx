import { Bar as RBar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, getUser } from '../lib/api'
import { Badge, Bar, Card, Empty, ErrorBox, PageHeader, Spinner, Stat, useFetch, AGENT_LABEL, fmtTime } from '../components/ui'
import { useLive } from '../lib/live'
import { useState } from 'react'

export default function Overview({ go }: { go: (id: string) => void }) {
  const user = getUser()
  const { data, error, loading, reload } = useFetch(() => api.get('/api/analytics/overview'), [], 5000)
  const { events } = useLive()
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  if (user.role === 'student') return <><PageHeader title="Welcome" sub="Ask the AI Copilot about the placement process, fair-hiring policy and how scores are produced." /><button className="btn btn-primary" onClick={() => go('copilot')}>Open AI Copilot</button></>
  const loadDemo = async () => { setBusy(true); setMsg(''); try { await api.post('/api/demo/load'); reload() } catch (e: any) { setMsg(e.message) } finally { setBusy(false) } }
  if (loading && !data) return <Spinner label="Loading overview..." />
  const d = data
  return (
    <>
      <PageHeader title="Overview" sub="Placement intelligence at a glance. Every figure comes from your database and the latest completed agent workflow."
        right={<div className="flex gap-2 items-center">{d?.llm_mode === 'demo' && <Badge tone="amber">Demo mode: rule-based agents</Badge>}<Badge tone="gray">DB: {d?.database?.split(' ')[0]}</Badge></div>} />
      {error && <ErrorBox msg={error} />}{msg && <ErrorBox msg={msg} />}
      {!d && !error ? <Card className="p-8 text-center"><Spinner label="Loading overview data..." /></Card> : null}
      {d && d.documents === 0 ? (
        <Card><Empty title="No resumes yet" hint="Upload PDF or DOCX resumes, or load 35 synthetic demo resumes with a sample software-developer job description."
          action={<div className="flex gap-2 justify-center"><button className="btn btn-primary" disabled={busy} onClick={loadDemo}>{busy ? 'Loading...' : 'Load demo cohort'}</button><button className="btn btn-ghost" onClick={() => go('documents')}>Upload resumes</button></div>} /></Card>
      ) : d && (<>
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          <Stat label="Documents processed" value={d.documents} hint={`${d.candidates} unique candidates`} />
          <Stat label="Active agents" value={`${d.active_agents}/${d.total_agents}`} />
          <Stat label="Completed workflows" value={d.completed_workflows} />
          <Stat label="Pending approvals" value={d.pending_approvals} hint={d.pending_approvals ? 'Needs your decision' : 'Nothing waiting'} />
          <Stat label="Candidate-job matches" value={d.matches} hint={d.last_job || 'Run a workflow'} />
        </div>
        {d.completed_workflows === 0 && <Card className="mt-4 p-4 flex items-center justify-between gap-3"><span className="text-sm">Resumes are loaded. Run the full analysis to see agents plan, delegate and validate.</span><button className="btn btn-primary" onClick={() => go('workflow')}>Start analysis</button></Card>}
        <div className="grid lg:grid-cols-3 gap-4 mt-4">
          <Card className="p-4 lg:col-span-2"><div className="font-semibold text-sm mb-2">Match score distribution</div>
            {d.score_distribution.length ? <div className="h-56"><ResponsiveContainer><BarChart data={d.score_distribution}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="range" fontSize={11} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip /><RBar dataKey="count" fill="#2f5bff" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div> : <Empty title="No scores yet" hint="Run a workflow to score candidates." />}</Card>
          <Card className="p-4"><div className="font-semibold text-sm mb-2">Skill gaps (share of candidates missing)</div>
            {d.skill_gaps.length ? <div className="space-y-2">{d.skill_gaps.map((g: any) => <div key={g.skill} className="text-xs"><div className="flex justify-between"><span>{g.skill}</span><span>{g.pct_missing}%</span></div><Bar pct={g.pct_missing} tone="violet" /></div>)}</div> : <Empty title="No gap analysis yet" />}</Card>
        </div>
        <Card className="p-4 mt-4"><div className="font-semibold text-sm mb-2">Recent agent activity</div>
          <div className="space-y-1 text-sm max-h-64 overflow-auto">
            {(events.length ? events : d.recent_events).filter((e: any) => ['message', 'agent_status', 'approval', 'plan'].includes(e.type)).slice(0, 12).map((e: any) => (
              <div key={e.id} className="flex gap-2"><span className="text-xs text-navy-700 w-20 shrink-0">{fmtTime(e.ts)}</span><span><b>{AGENT_LABEL[e.agent] || e.agent}</b>{e.to ? ` → ${AGENT_LABEL[e.to] || e.to}` : ''}: {e.summary}</span></div>))}
            {!events.length && !d.recent_events.length && <Empty title="No activity yet" />}</div></Card>
      </>)}
    </>)
}
