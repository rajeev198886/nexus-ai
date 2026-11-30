import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { api } from '../lib/api'
import { useLive } from '../lib/live'
import { AGENT_LABEL, Badge, Card, ErrorBox, PageHeader, Spinner, fmtTime, stateTone, useFetch } from '../components/ui'

const W = 720, H = 440, CX = W / 2, CY = H / 2, R = 165
const ORDER = ['data', 'skills', 'research', 'matching', 'reasoning', 'qa', 'automation']
const pos = (k: string) => { if (k === 'orchestrator') return { x: CX, y: CY }; const a = (ORDER.indexOf(k) / ORDER.length) * Math.PI * 2 - Math.PI / 2; return { x: CX + R * 1.45 * Math.cos(a), y: CY + R * 0.95 * Math.sin(a) } }
const fill: Record<string, string> = { active: '#2f5bff', completed: '#059669', failed: '#dc2626', idle: '#94a3c4' }

export default function CommandCenter() {
  const { data: agents, error, loading, reload } = useFetch(() => api.get('/api/agents'), [], 2000)
  const { data: runs, error: runError } = useFetch(() => api.get('/api/runs'), [], 4000)
  const { events, last } = useLive()
  const [pulse, setPulse] = useState<any>(null)
  useEffect(() => { if (last?.type === 'message' && last.agent && last.to) { setPulse({ id: last.id, from: last.agent, to: last.to }); reload() } }, [last?.id])
  if (loading && !agents) return <Spinner label="Loading agents..." />
  const msgs = events.filter(e => e.type === 'message').slice(0, 14)
  return (
    <>
      <PageHeader title="Agent Command Center" sub="The eight agents, their live state and the messages they exchange. Pulses on the graph are real inter-agent messages from the event stream." />
      {(error || runError) && <ErrorBox msg={error || runError} />}
      <div className="grid xl:grid-cols-3 gap-4">
        <Card className="p-3 xl:col-span-2 overflow-hidden">
          <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Agent collaboration graph">
            {ORDER.map(k => { const p = pos(k); return <line key={k} x1={CX} y1={CY} x2={p.x} y2={p.y} stroke="#d5dcef" strokeWidth={1.5} /> })}
            {pulse && <motion.circle key={pulse.id} r={6} fill="#7c3aed" initial={{ cx: pos(pulse.from).x, cy: pos(pulse.from).y, opacity: 1 }}
              animate={{ cx: pos(pulse.to).x, cy: pos(pulse.to).y, opacity: [1, 1, 0] }} transition={{ duration: 1.1 }} />}
            {agents?.map((a: any) => { const p = pos(a.key); const c = fill[a.state]; const big = a.key === 'orchestrator'; return (
              <g key={a.key}>
                {a.state === 'active' && <circle cx={p.x} cy={p.y} fill="none" stroke={c} strokeWidth={2} className="pulse-ring" />}
                <circle cx={p.x} cy={p.y} r={big ? 30 : 22} fill={c} opacity={0.95} />
                <text x={p.x} y={p.y + 4} textAnchor="middle" fontSize={big ? 11 : 10} fill="#fff" fontWeight={700}>{a.state}</text>
                <text x={p.x} y={p.y + (big ? 48 : 40)} textAnchor="middle" fontSize={11} fill="#0b1b3a" fontWeight={600}>{a.name.replace(' Agent', '')}</text>
              </g>) })}
          </svg>
        </Card>
        <Card className="p-4"><div className="font-semibold text-sm mb-2">Inter-agent messages</div>
          <div className="space-y-2 max-h-[400px] overflow-auto">{msgs.length ? msgs.map(e => <div key={e.id} className="text-xs"><span className="text-navy-700">{fmtTime(e.ts)}</span> <b>{AGENT_LABEL[e.agent || '']}</b> → <b>{AGENT_LABEL[e.to || '']}</b><div className="text-navy-800">{e.summary}</div></div>) : <div className="text-sm text-navy-700">No messages yet. Start a workflow to see agents collaborate.</div>}</div></Card>
      </div>
      <div className="grid md:grid-cols-2 xl:grid-cols-4 gap-4 mt-4">
        {agents?.map((a: any) => (
          <Card key={a.key} className="p-4"><div className="flex items-center justify-between"><div className="font-semibold text-sm">{a.name}</div><Badge tone={stateTone(a.state)}>{a.state}</Badge></div>
            <p className="text-xs text-navy-700 mt-1">{a.role}</p>
            <div className="text-xs mt-2 truncate" title={a.current_task}>{a.current_task || 'Waiting for a task'}</div>
            <div className="text-xs text-navy-700 mt-2">{a.tasks_completed} completed · {a.failures} failed</div>
            {a.tools?.length > 0 && <div className="mt-2 flex gap-1 flex-wrap">{a.tools.map((t: string) => <Badge key={t}>{t}</Badge>)}</div>}</Card>))}
      </div>
      <Card className="p-4 mt-4"><div className="font-semibold text-sm mb-2">Execution history</div>
        <table className="w-full"><thead><tr><th>Request</th><th>Intent</th><th>Status</th><th>Mode</th><th>Started</th></tr></thead><tbody>
          {(runs || []).slice(0, 10).map((r: any) => <tr key={r.id}><td className="max-w-md truncate">{r.message}</td><td>{r.intent}</td><td><Badge tone={stateTone(r.status === 'completed' ? 'completed' : r.status === 'running' ? 'active' : 'failed')}>{r.status}</Badge></td><td>{r.mode}</td><td>{fmtTime(r.created_at)}</td></tr>)}
          {!runs?.length && <tr><td colSpan={5} className="text-navy-700">No runs yet.</td></tr>}</tbody></table></Card>
    </>)
}
