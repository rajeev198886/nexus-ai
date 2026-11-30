export const getToken = () => localStorage.getItem('nx_token')
export const setSession = (token: string, user: any) => { localStorage.setItem('nx_token', token); localStorage.setItem('nx_user', JSON.stringify(user)) }
export const clearSession = () => { localStorage.removeItem('nx_token'); localStorage.removeItem('nx_user') }
export const getUser = (): any => { try { return JSON.parse(localStorage.getItem('nx_user') || 'null') } catch { return null } }

async function req(path: string, opts: RequestInit = {}): Promise<any> {
  const headers: Record<string, string> = { ...(opts.headers as any) }
  const t = getToken()
  if (t) headers['Authorization'] = 'Bearer ' + t
  if (opts.body && !(opts.body instanceof FormData)) headers['Content-Type'] = 'application/json'
  let r: Response
  try { r = await fetch(path, { ...opts, headers }) }
  catch { throw new Error('Cannot reach the NEXUS API. Make sure the backend is running and try again.') }
  if (r.status === 401 && !path.includes('/auth/login')) { clearSession(); location.reload() }
  if (!r.ok) {
    let detail = r.statusText || `Request failed (${r.status})`
    try { const j = await r.json(); detail = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail) } catch {}
    throw new Error(detail)
  }
  return r.json()
}

export const api = {
  get: (p: string) => req(p),
  post: (p: string, body?: any) => req(p, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  del: (p: string) => req(p, { method: 'DELETE' }),
  upload: (files: File[]) => { const fd = new FormData(); files.forEach(f => fd.append('files', f)); return req('/api/documents/upload', { method: 'POST', body: fd }) },
  download: async (path: string, filename: string) => {
    const r = await fetch(path, { headers: { Authorization: 'Bearer ' + getToken() } })
    if (!r.ok) throw new Error('Download failed')
    const url = URL.createObjectURL(await r.blob())
    const a = document.createElement('a'); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url)
  },
}
