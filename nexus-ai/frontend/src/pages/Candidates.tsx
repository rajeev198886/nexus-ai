import { useState } from 'react'
import { api } from '../lib/api'
import { Badge, Bar, Card, Empty, ErrorBox, PageHeader, Spinner, useFetch } from '../components/ui'

export default function Candidates() {
  const { data, error, loading } = useFetch(() => api.get('/api/candidates'), [])
  const [q, setQ] = useState('')
  const [sel, setSel] = useState<any>(null)
  const [reveal, setReveal] = useState(false)
  const [detailError, setDetailError] = useState('')
  const [detailBusy, setDetailBusy] = useState(false)
  const open = async (id: string, rv = false) => { setDetailBusy(true); setDetailError(''); try { setReveal(rv); setSel(await api.get(`/api/candidates/${id}?reveal=${rv}`)) } catch (e: any) { setDetailError(e.message) } finally { setDetailBusy(false) } }
  const rows = (data || []).filter((c: any) => (c.name + ' ' + c.skills.join(' ')).toLowerCase().includes(q.toLowerCase()))
  return (
    <>
      <PageHeader title="Candidate Intelligence" sub="Structured profiles extracted from resumes. Contact details are masked by default; revealing them is recorded in the audit log." />
      {error && <ErrorBox msg={error} />}{detailError && <ErrorBox msg={detailError} />}
      <div className="grid lg:grid-cols-5 gap-4">
        <Card className="lg:col-span-3 overflow-auto max-h-[75vh]">
          <div className="p-3"><input className="input" placeholder="Search by name or skill" value={q} onChange={e => setQ(e.target.value)} aria-label="Search candidates" /></div>
          {loading ? <div className="p-4"><Spinner /></div> : !rows.length ? <Empty title="No candidates" hint="Upload resumes first." /> :
            <table className="w-full"><thead><tr><th>Name</th><th>Skills</th><th>Exp.</th><th>Projects</th><th>Data</th></tr></thead><tbody>
              {rows.map((c: any) => <tr key={c.id} onClick={() => open(c.id)} className={`cursor-pointer hover:bg-navy-50 ${sel?.id === c.id ? 'bg-electric-100/50' : ''}`}>
                <td className="font-semibold">{c.name}</td><td className="text-xs">{c.skills.slice(0, 5).join(', ')}{c.skills.length > 5 ? ` +${c.skills.length - 5}` : ''}</td><td>{c.experience_months} mo</td><td>{c.projects.length}</td>
                <td className="w-24"><Bar pct={c.completeness * 100} /></td></tr>)}</tbody></table>}
        </Card>
        <Card className="lg:col-span-2 p-4 max-h-[75vh] overflow-auto">
          {detailBusy ? <div className="p-4"><Spinner label="Loading candidate profile…" /></div> : !sel ? <Empty title="Select a candidate" hint="Profile, evidence and data-quality flags appear here." /> : (
            <div className="space-y-3 text-sm">
              <div><h3 className="text-lg font-semibold">{sel.name}</h3>
                <div className="text-xs text-navy-700">{sel.email || 'no email'} · {sel.phone || 'no phone'} <button className="underline ml-2" onClick={() => open(sel.id, !reveal)}>{reveal ? 'Mask' : 'Reveal'}</button></div></div>
              {sel.flags.length > 0 && <div className="rounded bg-red-50 text-red-800 p-2 text-xs">{sel.flags.join('; ')}</div>}
              {sel.missing_fields.length > 0 && <div>Missing: {sel.missing_fields.map((m: string) => <Badge key={m} tone="amber">{m}</Badge>)}</div>}
              <div><div className="font-semibold">Education</div>{sel.education.map((e: any, i: number) => <div key={i} className="text-xs">{e.degree} · {e.institution || 'n/a'} · {e.year || '?'} · CGPA {e.cgpa ?? 'n/a'}</div>)}</div>
              <div><div className="font-semibold mb-1">Skills <span className="text-xs font-normal text-navy-700">(green = backed by project or experience)</span></div>
                <div className="flex gap-1 flex-wrap">{sel.skills.map((s: string) => <Badge key={s} tone={(sel.skill_evidence[s] || []).some((e: string) => !e.startsWith('skills section')) ? 'green' : 'gray'}>{s}</Badge>)}</div></div>
              <div><div className="font-semibold">Projects</div>{sel.projects.map((p: any, i: number) => <div key={i} className="text-xs mb-1"><b>{p.title}</b> {p.skills.map((s: string) => <Badge key={s} tone="blue">{s}</Badge>)}<div className="text-navy-700">{p.text}</div></div>)}{!sel.projects.length && <div className="text-xs text-navy-700">None found</div>}</div>
              <div><div className="font-semibold">Experience</div>{sel.experience.map((e: any, i: number) => <div key={i} className="text-xs">{e.role} ({e.months} mo)</div>)}{!sel.experience.length && <div className="text-xs text-navy-700">None found</div>}</div>
              <div><div className="font-semibold">Interests</div><div className="text-xs">{sel.interests.join(', ') || 'none listed'}</div></div>
            </div>)}
        </Card>
      </div>
    </>)
}
