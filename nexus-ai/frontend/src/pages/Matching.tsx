import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Bar, Card, Empty, ErrorBox, PageHeader, Spinner, bandTone, useFetch } from '../components/ui'

const KEYS = ['skills', 'semantic', 'experience', 'education', 'projects']
const DEF: Record<string, number> = { skills: 40, semantic: 20, experience: 10, education: 10, projects: 20 }
const COLORS: Record<string, string> = { skills: '#2f5bff', semantic: '#7c3aed', experience: '#0ea5e9', education: '#10b981', projects: '#f59e0b' }

export default function Matching() {
  const { data: jobs, error: jobsError, reload } = useFetch(() => api.get('/api/jobs'), [])
  const [jobId, setJobId] = useState('')
  const [w, setW] = useState<Record<string, number>>(DEF)
  const [out, setOut] = useState<any>(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [savingJob, setSavingJob] = useState(false)
  const [open, setOpen] = useState('')
  const [jdText, setJdText] = useState('Title: \nRequired skills:\n\nPreferred skills:\n')
  useEffect(() => { if (jobs?.length && !jobId) setJobId(jobs[0].id) }, [jobs])
  useEffect(() => {
    if (!jobId) return
    const t = setTimeout(async () => { setBusy(true); setErr(''); try { setOut(await api.post('/api/matching/rank', { job_id: jobId, weights: w })) } catch (e: any) { setErr(e.message) } finally { setBusy(false) } }, 350)
    return () => clearTimeout(t)
  }, [jobId, JSON.stringify(w)])
  const addJob = async () => { setSavingJob(true); setErr(''); try { const j = await api.post('/api/jobs', { title: '', text: jdText }); await reload(); setJobId(j.id) } catch (e: any) { setErr(e.message) } finally { setSavingJob(false) } }
  const total = KEYS.reduce((s, k) => s + w[k], 0) || 1
  return (
    <>
      <PageHeader title="Opportunity Matching" sub="Scores are transparent weighted sums. Change the weights and the ranking recalculates. Name, gender, age, photo, location and institution are never used." />
      {err && <ErrorBox msg={err} />}
      {jobsError && <ErrorBox msg={jobsError} />}
      <div className="grid lg:grid-cols-3 gap-4">
        <div className="space-y-4">
          <Card className="p-4"><div className="font-semibold text-sm mb-2">Job description</div>
            <select className="input" value={jobId} onChange={e => setJobId(e.target.value)} aria-label="Job"><option value="">Select a job description</option>{jobs?.map((j: any) => <option key={j.id} value={j.id}>{j.title}</option>)}</select>
            {jobs?.find((j: any) => j.id === jobId) && <div className="mt-2 text-xs space-y-1"><div>Required: {jobs.find((j: any) => j.id === jobId).parsed.required_skills.map((s: string) => <Badge key={s} tone="blue">{s}</Badge>)}</div>
              <div>Preferred: {jobs.find((j: any) => j.id === jobId).parsed.preferred_skills.map((s: string) => <Badge key={s} tone="violet">{s}</Badge>)}</div></div>}
            <details className="mt-3"><summary className="text-sm cursor-pointer font-semibold">Add a job description</summary>
              <textarea className="input mt-2 h-36 font-mono text-xs" value={jdText} onChange={e => setJdText(e.target.value)} />
              <button className="btn btn-primary mt-2" disabled={savingJob || jdText.trim().length < 20} onClick={addJob}>{savingJob ? 'Saving job…' : 'Parse and save'}</button></details></Card>
          <Card className="p-4"><div className="font-semibold text-sm mb-2">Scoring weights</div>
            {KEYS.map(k => <label key={k} className="block mb-2 text-xs"><div className="flex justify-between"><span className="capitalize">{k}</span><span>{Math.round((w[k] / total) * 100)}%</span></div>
              <input type="range" min={0} max={100} value={w[k]} className="w-full accent-electric" onChange={e => setW({ ...w, [k]: +e.target.value })} aria-label={`${k} weight`} /></label>)}
          <button className="btn btn-ghost" onClick={() => setW({ ...DEF })}>Reset defaults</button>
            {out && <div className="text-xs text-navy-700 mt-2">Semantic engine: {out.embedder}</div>}</Card>
          {out?.fairness && <Card className="p-4"><div className="font-semibold text-sm mb-1">Fairness screening</div>
            {out.fairness.flags.length ? out.fairness.flags.map((f: string, i: number) => <div key={i} className="text-xs text-amber-800 mb-1">{f}</div>) : <div className="text-xs text-emerald-700">No group-level disparity signals.</div>}
            <div className="text-xs text-navy-700 mt-1">{out.fairness.note}</div></Card>}
        </div>
        <Card className="lg:col-span-2 overflow-auto max-h-[80vh]">
          {!jobId ? <Empty title="No job description selected" hint="Choose a saved job or add a job description to rank candidates." /> : !out ? <div className="p-4">{err ? <Empty title="Could not rank candidates" hint={err} /> : <Spinner label="Ranking candidates…" />}</div> : (
            <><div className="p-3 flex gap-3 text-xs items-center flex-wrap">{KEYS.map(k => <span key={k} className="flex items-center gap-1"><i className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: COLORS[k] }} />{k}</span>)}{busy && <Spinner />}</div>
              <table className="w-full"><thead><tr><th>#</th><th>Candidate</th><th>Score</th><th className="w-56">Contribution</th><th>Missing required</th></tr></thead><tbody>
                {out.ranking.map((r: any) => (<>
                  <tr key={r.candidate_id} className="cursor-pointer hover:bg-navy-50" onClick={() => setOpen(open === r.candidate_id ? '' : r.candidate_id)}>
                    <td>{r.rank}</td><td className="font-semibold">{r.name} <Badge tone={bandTone(r.band)}>{r.band}</Badge></td><td className="font-display font-semibold">{r.total}</td>
                    <td><div className="flex h-2.5 rounded overflow-hidden bg-navy-100">{KEYS.map(k => <div key={k} style={{ width: `${r.contributions[k]}%`, background: COLORS[k] }} title={`${k}: ${r.contributions[k]}`} />)}</div></td>
                    <td className="text-xs">{r.missing_required.join(', ') || '-'}</td></tr>
                  {open === r.candidate_id && <tr key={r.candidate_id + 'x'}><td colSpan={5} className="bg-navy-50 text-xs space-y-1"><div><b>Explanation:</b> {r.explanation}</div>
                    {r.strengths.map((s: string, i: number) => <div key={i} className="text-emerald-800">+ {s}</div>)}{r.gaps.map((s: string, i: number) => <div key={i} className="text-amber-800">- {s}</div>)}</td></tr>}</>))}</tbody></table></>)}
        </Card>
      </div>
    </>)
}
