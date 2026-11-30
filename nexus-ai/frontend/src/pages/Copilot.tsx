import { useEffect, useRef, useState } from 'react'
import { Send } from 'lucide-react'
import { api, getUser } from '../lib/api'
import { Card, ErrorBox, PageHeader } from '../components/ui'
import { RunPanel } from '../components/RunView'

const STAFF = ['Analyze all uploaded resumes', 'Identify candidates suitable for Python developer positions', 'Find the most common skill gaps',
  'Generate a placement readiness report', 'Compare candidates against the job description', 'Recommend training programs']
const STUDENT = ['What is the policy on automatic rejection?', 'How are candidate scores calculated?', 'What does the placement process look like?']

export default function Copilot() {
  const user = getUser()
  const [msgs, setMsgs] = useState<any[]>([])
  const [text, setText] = useState('')
  const [conv, setConv] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { api.get('/api/copilot/history').then(h => { if (h[0]) { setConv(h[0].id); setMsgs(h[0].messages.filter((m: any) => m.role === 'user').map((m: any) => ({ role: 'user', text: m.text, run: m.run_id }))) } }).catch(() => {}) }, [])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [msgs])
  const send = async (t: string) => {
    if (!t.trim() || busy) return
    setBusy(true); setErr(''); setText('')
    try { const r = await api.post('/api/copilot/chat', { message: t, conversation_id: conv }); setConv(r.conversation_id); setMsgs(m => [...m, { role: 'user', text: t, run: r.run_id }]) }
    catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  const sug = user.role === 'student' ? STUDENT : STAFF
  return (
    <div className="flex flex-col min-h-[calc(100vh-4rem)]">
      <PageHeader title="AI Copilot" sub="Ask in plain language. The orchestrator plans the work, delegates to specialist agents, validates the result and answers with evidence. The conversation remembers your job description." />
      <div className="flex-1 min-h-64 overflow-auto space-y-4 pr-1">
        {msgs.length === 0 && <Card className="p-5"><div className="font-semibold mb-2">Try a command</div><div className="flex flex-wrap gap-2">{sug.map(s => <button key={s} className="btn btn-ghost" onClick={() => send(s)}>{s}</button>)}</div></Card>}
        {msgs.map((m, i) => (
          <div key={i} className="space-y-3">
            <div className="flex justify-end"><div className="bg-electric text-white rounded-2xl rounded-br-sm px-4 py-2 text-sm max-w-xl">{m.text}</div></div>
            <Card className="p-4"><RunPanel runId={m.run} /></Card>
          </div>))}
        <div ref={end} />
      </div>
      {err && <ErrorBox msg={err} />}
      {msgs.length > 0 && <div className="flex gap-2 flex-wrap py-2">{sug.slice(0, 4).map(s => <button key={s} className="btn btn-ghost text-xs" onClick={() => send(s)}>{s}</button>)}</div>}
      <div className="flex gap-2 pt-2">
        <input className="input" placeholder="Ask the copilot..." value={text} maxLength={2000} onChange={e => setText(e.target.value)} onKeyDown={e => e.key === 'Enter' && send(text)} aria-label="Message" />
        <button className="btn btn-primary" disabled={busy || !text.trim()} onClick={() => send(text)}><Send className="h-4 w-4" />Send</button>
      </div>
    </div>)
}
