import { useState } from 'react'
import { api } from '../lib/api'
import { Badge, Card, Empty, ErrorBox, PageHeader, Spinner, fmtTime, stateTone, useFetch } from '../components/ui'
import { RunPanel } from '../components/RunView'

export default function Automation() {
  const { data: jobs } = useFetch(() => api.get('/api/jobs'), [])
  const { data: settings } = useFetch(() => api.get('/api/settings'), [])
  const { data: aps, reload: rAps } = useFetch(() => api.get('/api/approvals'), [], 3000)
  const { data: outbox, reload: rOut } = useFetch(() => api.get('/api/outbox'), [], 5000)
  const { data: reports } = useFetch(() => api.get('/api/reports'), [], 5000)
  const { data: runs, reload: rRuns } = useFetch(() => api.get('/api/runs'), [], 4000)
  const [jobId, setJobId] = useState('')
  const [topN, setTopN] = useState(10)
  const [intent, setIntent] = useState('full_analysis')
  const [fault, setFault] = useState('')
  const [runId, setRunId] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [notes, setNotes] = useState<Record<string, string>>({})
  const start = async () => { setBusy(true); setErr(''); try { const r = await api.post('/api/runs', { message: `Run ${intent.replace('_', ' ')}`, intent, job_id: jobId, top_n: topN, inject_failure: fault }); setRunId(r.run_id); rRuns() } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  const decide = async (id: string, decision: string) => { setBusy(true); setErr(''); try { await api.post(`/api/approvals/${id}/decision`, { decision, note: notes[id] || '' }); rAps(); rOut() } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  const pending = (aps || []).filter((a: any) => a.status === 'pending')
  return (
    <>
      <PageHeader title="Workflow Automation" sub="Start an agent workflow, then review what it prepared. External actions such as emailing candidates only run after you approve them."
        right={<button className="btn btn-ghost" onClick={() => { location.hash = 'decision' }}>Open Decision Engine</button>} />
      {err && <ErrorBox msg={err} />}
      <div className="grid lg:grid-cols-3 gap-4">
        <Card className="p-4 space-y-3"><div className="font-semibold text-sm">Start a workflow</div>
          <label className="block text-xs font-semibold">Workflow<select className="input mt-1" value={intent} onChange={e => setIntent(e.target.value)}>
            <option value="full_analysis">Full analysis: shortlist, report, approvals</option><option value="readiness_report">Placement readiness report</option><option value="skill_gap">Skill gap analysis</option><option value="training">Training recommendations</option><option value="analyze_resumes">Analyze resumes</option></select></label>
          <label className="block text-xs font-semibold">Job description<select className="input mt-1" value={jobId} onChange={e => setJobId(e.target.value)}><option value="">Latest saved</option>{jobs?.map((j: any) => <option key={j.id} value={j.id}>{j.title}</option>)}</select></label>
          <label className="block text-xs font-semibold">Shortlist size<input type="number" min={1} max={50} className="input mt-1" value={topN} onChange={e => setTopN(+e.target.value)} /></label>
          {settings?.fault_injection && <label className="block text-xs font-semibold">Inject a transient fault (recovery demo)<select className="input mt-1" value={fault} onChange={e => setFault(e.target.value)}><option value="">None</option>{['skills', 'matching', 'reasoning', 'research'].map(a => <option key={a} value={a}>{a} agent</option>)}</select></label>}
          <button className="btn btn-primary w-full" disabled={busy || !jobs?.length} onClick={start}>{busy ? 'Starting workflow…' : jobs?.length ? 'Start workflow' : 'Add a job description first'}</button>
          {!jobs?.length && <p className="text-sm text-amber-800">Save a job description in Opportunity Matching before you start an analysis.</p>}</Card>
        <Card className="p-4 lg:col-span-2">{runId ? <RunPanel runId={runId} /> : <Empty title="No run selected" hint="Start a workflow to watch the agents work, or pick a past run below." />}</Card>
      </div>
      <Card className="mt-4"><div className="p-3 font-semibold text-sm">Pending human approvals ({pending.length})</div>
        {!pending.length ? <Empty title="Nothing waiting" hint="Approval requests appear after a full analysis." /> : pending.map((a: any) => (
          <div key={a.id} className="border-t border-navy-100 p-3 space-y-2"><div className="flex items-center gap-2 flex-wrap"><Badge tone="amber">pending</Badge><b className="text-sm">{a.title}</b></div>
            {a.payload.messages && <details className="text-xs"><summary className="cursor-pointer">Preview first message (to {a.payload.messages[0]?.to})</summary><pre className="whitespace-pre-wrap bg-navy-50 p-2 rounded mt-1">{a.payload.messages[0]?.subject}{'\n\n'}{a.payload.messages[0]?.body}</pre></details>}
            {a.payload.candidate_ids && <div className="text-xs text-navy-700">{a.payload.candidate_ids.length} candidates in the shortlist</div>}
            <div className="flex gap-2"><input className="input" placeholder="Decision note (optional)" value={notes[a.id] || ''} onChange={e => setNotes({ ...notes, [a.id]: e.target.value })} />
              <button className="btn btn-primary" disabled={busy} onClick={() => decide(a.id, 'approve')}>Approve</button><button className="btn btn-ghost" disabled={busy} onClick={() => decide(a.id, 'reject')}>Reject</button></div></div>))}</Card>
      <div className="grid lg:grid-cols-2 gap-4 mt-4">
        <Card className="overflow-auto"><div className="p-3 font-semibold text-sm">Decision history and outbox</div><table className="w-full"><thead><tr><th>Action</th><th>Status</th><th>By</th></tr></thead><tbody>
          {(aps || []).filter((a: any) => a.status !== 'pending').map((a: any) => <tr key={a.id}><td className="text-xs">{a.title}</td><td><Badge tone={stateTone(a.status === 'approved' ? 'completed' : 'failed')}>{a.status}</Badge></td><td className="text-xs">{a.decided_by}</td></tr>)}</tbody></table>
          <div className="px-3 py-2 text-xs text-navy-700">Outbox: {outbox?.length || 0} message(s) queued through the adapter stub (no real email is sent until you plug in SMTP/SES).</div></Card>
        <Card className="overflow-auto"><div className="p-3 font-semibold text-sm">Run history</div><table className="w-full"><thead><tr><th>Request</th><th>Status</th><th>When</th><th></th></tr></thead><tbody>
          {(runs || []).slice(0, 8).map((r: any) => <tr key={r.id}><td className="text-xs max-w-[180px] truncate">{r.message}</td><td><Badge tone={stateTone(r.status === 'completed' ? 'completed' : r.status === 'running' ? 'active' : 'failed')}>{r.status}</Badge></td><td className="text-xs">{fmtTime(r.created_at)}</td>
            <td className="whitespace-nowrap"><button className="btn btn-ghost" onClick={() => setRunId(r.id)}>View</button>{(r.status === 'failed' || r.status === 'partial') && <button className="btn btn-violet ml-1" onClick={async () => { try { setErr(''); await api.post(`/api/runs/${r.id}/retry`); setRunId(r.id); rRuns() } catch (e: any) { setErr(e.message) } }}>Resume</button>}</td></tr>)}</tbody></table></Card>
      </div>
      {reports && reports.length > 0 && <Card className="mt-4 p-4"><div className="font-semibold text-sm mb-2">Reports</div>{reports.slice(0, 4).map((r: any) => <div key={r.id} className="flex items-center justify-between text-sm py-1"><span>{r.title}</span><span className="flex gap-2">{r.formats.map((f: string) => <button key={f} className="btn btn-ghost" onClick={() => api.download(`/api/reports/${r.id}/download?format=${f}`, `placement-report.${f}`)}>{f.toUpperCase()}</button>)}</span></div>)}</Card>}
    </>)
}
