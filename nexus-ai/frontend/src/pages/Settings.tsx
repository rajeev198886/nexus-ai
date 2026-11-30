import { api, getUser } from '../lib/api'
import { Badge, Card, ErrorBox, PageHeader, Spinner, fmtTime, useFetch } from '../components/ui'

export default function SettingsPage() {
  const user = getUser()
  const { data: s, error, loading } = useFetch(() => api.get('/api/settings'), [])
  const { data: tools, error: toolsError } = useFetch(() => api.get('/api/tools'), [])
  const { data: audit, error: auditError } = useFetch(() => (user.role === 'admin' ? api.get('/api/audit') : Promise.resolve([])), [])
  if (loading) return <Spinner />
  if (!s) return <><PageHeader title="Settings" sub="System status and access details." /><ErrorBox msg={error || 'Could not load system settings.'} /></>
  return (
    <>
      <PageHeader title="Settings" sub="Runtime configuration is environment-based (see .env.example). This page shows the active configuration; secrets are never displayed." />
      {(toolsError || auditError) && <ErrorBox msg={toolsError || auditError} />}
      <div className="grid lg:grid-cols-2 gap-4">
        <Card className="p-4 space-y-2 text-sm"><div className="font-semibold">System</div>
          <div>LLM: <Badge tone={s.llm_mode === 'llm' ? 'violet' : 'amber'}>{s.llm_mode === 'llm' ? `Claude (${s.model})` : 'Demo mode - set ANTHROPIC_API_KEY'}</Badge></div>
          <div>Database: <Badge>{s.database}</Badge></div><div>Semantic engine: <Badge>{s.embedder}</Badge></div>
          <div>Max upload: {s.max_upload_mb} MB · Retries per agent step: {s.max_retries} · Step delay: {s.agent_step_delay}s</div>
          <div>Fault injection: {s.fault_injection ? 'enabled (demo only)' : 'disabled'}</div></Card>
        <Card className="p-4 space-y-2 text-sm"><div className="font-semibold">Responsible AI</div>
          <div>Default weights: {Object.entries(s.default_weights).map(([k, v]: any) => `${k} ${Math.round(v * 100)}%`).join(', ')}</div>
          <div className="text-xs">Excluded from scoring: {s.protected_attributes_excluded.map((a: string) => <Badge key={a}>{a}</Badge>)}</div>
          <div className="text-xs text-navy-700">No candidate is rejected by an AI score. Every shortlist and external message needs a named human approver.</div></Card>
        <Card className="p-4 text-sm"><div className="font-semibold mb-2">Roles</div>{Object.entries(s.roles).map(([r, d]: any) => <div key={r}><Badge tone="violet">{r}</Badge> {d}</div>)}</Card>
        <Card className="p-4 text-sm"><div className="font-semibold mb-2">Tool registry</div>{tools?.map((t: any) => <div key={t.name} className="mb-1"><Badge tone={t.risk === 'external' ? 'red' : t.risk === 'write' ? 'amber' : 'green'}>{t.risk}</Badge> <b>{t.name}</b> <span className="text-xs text-navy-700">{t.description}{t.requires_approval ? ' (needs approval)' : ''}</span></div>)}</Card>
      </div>
      {user.role === 'admin' && <Card className="mt-4 overflow-auto max-h-96"><div className="p-3 font-semibold text-sm">Audit log</div><table className="w-full"><thead><tr><th>Time</th><th>User</th><th>Action</th><th>Detail</th></tr></thead><tbody>
        {audit?.map((a: any, i: number) => <tr key={i}><td className="text-xs">{fmtTime(a.ts)}</td><td className="text-xs">{a.email}</td><td className="text-xs">{a.action}</td><td className="text-xs">{JSON.stringify(a.detail)}</td></tr>)}</tbody></table></Card>}
    </>)
}
