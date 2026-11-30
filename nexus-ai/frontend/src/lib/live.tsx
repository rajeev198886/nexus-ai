import { createContext, useContext, useEffect, useRef, useState, ReactNode } from 'react'
import { getToken } from './api'

type Ev = { id: string; type: string; agent?: string; to?: string; summary: string; ts: number; level?: string; data?: any; run_id?: string }
const Ctx = createContext<{ events: Ev[]; connected: boolean; last?: Ev }>({ events: [], connected: false })
export const useLive = () => useContext(Ctx)

export function LiveProvider({ children }: { children: ReactNode }) {
  const [events, setEvents] = useState<Ev[]>([])
  const [connected, setConnected] = useState(false)
  const [last, setLast] = useState<Ev | undefined>()
  const ref = useRef<WebSocket | null>(null)
  useEffect(() => {
    let stop = false, timer: any
    const connect = () => {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      const ws = new WebSocket(`${proto}://${location.host}/ws/events?token=${getToken()}`)
      ref.current = ws
      ws.onopen = () => setConnected(true)
      ws.onmessage = m => { const e = JSON.parse(m.data); setLast(e); setEvents(p => [e, ...p].slice(0, 120)) }
      ws.onclose = () => { setConnected(false); if (!stop) timer = setTimeout(connect, 2000) }
    }
    connect()
    return () => { stop = true; clearTimeout(timer); ref.current?.close() }
  }, [])
  return <Ctx.Provider value={{ events, connected, last }}>{children}</Ctx.Provider>
}
