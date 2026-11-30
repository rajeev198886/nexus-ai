import { useRef, useState } from 'react'
import { Upload } from 'lucide-react'
import { api } from '../lib/api'
import { Badge, Bar, Card, Empty, ErrorBox, PageHeader, Spinner, useFetch } from '../components/ui'

export default function Documents() {
  const { data, loading, reload } = useFetch(() => api.get('/api/documents'), [])
  const [busy, setBusy] = useState(false)
  const [res, setRes] = useState<any[]>([])
  const [err, setErr] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const upload = async (files: File[]) => {
    if (!files.length) return
    setBusy(true); setErr('')
    try { const r = await api.upload(files); setRes(r.results); reload() } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  const act = async (fn: () => Promise<any>) => { setBusy(true); setErr(''); try { await fn(); reload() } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }
  return (
    <>
      <PageHeader title="Document Intelligence" sub="Upload PDF or DOCX resumes (max 5 MB each). Files are validated by type, size and content before text and structured profiles are extracted."
        right={<div className="flex gap-2"><button className="btn btn-ghost" disabled={busy} onClick={() => act(() => api.post('/api/demo/load'))}>Load demo cohort (35 synthetic)</button>
          {data?.some((d: any) => d.is_demo) && <button className="btn btn-ghost" disabled={busy} onClick={() => act(() => api.del('/api/demo'))}>Remove demo data</button>}</div>} />
      {err && <ErrorBox msg={err} />}
      <div onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); upload(Array.from(e.dataTransfer.files)) }}
        className="rounded-xl border-2 border-dashed border-electric/40 bg-electric-100/40 p-10 text-center">
        <Upload className="h-6 w-6 mx-auto text-electric" /><p className="mt-2 text-sm">Drop resumes here or</p>
        <button className="btn btn-primary mt-2" disabled={busy} onClick={() => input.current?.click()}>{busy ? 'Processing...' : 'Choose files'}</button>
        <input ref={input} type="file" multiple accept=".pdf,.docx" className="hidden" onChange={e => { upload(Array.from(e.target.files || [])); e.currentTarget.value = '' }} />
      </div>
      {res.length > 0 && <Card className="p-3 mt-4 text-sm"><div className="font-semibold mb-1">Last upload: {res.filter(r => r.ok).length} accepted, {res.filter(r => !r.ok).length} rejected</div>
        {res.filter(r => !r.ok).map((r, i) => <div key={i} className="text-red-700">{r.filename}: {r.error}</div>)}</Card>}
      <Card className="mt-4 overflow-auto">
        {loading ? <div className="p-4"><Spinner /></div> : !data?.length ? <Empty title="No documents yet" hint="Upload resumes or load the demo cohort." /> :
          <table className="w-full"><thead><tr><th>File</th><th>Type</th><th>Completeness</th><th>Missing</th><th>Flags</th><th></th></tr></thead><tbody>
            {data.map((d: any) => (
              <tr key={d.id}><td>{d.filename} {d.is_demo && <Badge tone="amber">synthetic</Badge>}{d.duplicate_of && <Badge tone="red">duplicate</Badge>}</td><td>{d.ext}</td>
                <td className="w-40"><Bar pct={(d.completeness || 0) * 100} /><span className="text-xs">{Math.round((d.completeness || 0) * 100)}%</span></td>
                <td>{d.missing_fields.map((m: string) => <Badge key={m} tone="amber">{m}</Badge>)}</td><td className="text-xs text-red-700">{d.flags.join('; ')}</td>
                <td><button className="btn btn-ghost" onClick={() => act(() => api.del('/api/documents/' + d.id))}>Delete</button></td></tr>))}</tbody></table>}
      </Card>
    </>)
}
