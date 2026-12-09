const env = import.meta.env

export const config = {
  mock: (env.VITE_MOCK ?? 'true') === 'true',
  // Pages read the demo store (no backend) unless VITE_DEMO=false.
  demo: (env.VITE_DEMO ?? 'true') === 'true',
  // Ask AJEER answers from the gateway agent (GPT + policy service) instead of the local demo brain.
  liveAgent: env.VITE_AGENT_LIVE === 'true',
  // The 3D Lexus in the hero (used with its author's permission, credited under it). VITE_CAR_3D=false shows a photo.
  car3d: env.VITE_CAR_3D !== 'false',
  gateway: env.VITE_GATEWAY_URL ?? 'http://localhost:8000',
  vision: env.VITE_VISION_URL ?? 'http://localhost:8001',
  policy: env.VITE_POLICY_URL ?? 'http://localhost:8002',
  decision: env.VITE_DECISION_URL ?? 'http://localhost:8003',
}

// Login token from POST /auth/login, sent to the gateway as "Authorization: Bearer <token>".
// Kept per browser tab (sessionStorage), so a renter tab and an office tab can be open side by side without
// logging each other out. Closing the tab signs it out.
const TOKEN = 'ajeer-token'
export const getToken = () => sessionStorage.getItem(TOKEN)
export const setToken = (t) => (t ? sessionStorage.setItem(TOKEN, t) : sessionStorage.removeItem(TOKEN))

// Two tabs of the same browser (renter and office side by side): a change made in one tells the other right away,
// so it refreshes at once instead of waiting for its next background refresh. Other browsers still use the timer.
const PING = 'ajeer-ping'
const ping = () => { try { localStorage.setItem(PING, String(Date.now())) } catch { /* storage blocked: the timer still works */ } }
export function onPing(fn) {
  let t
  const h = (e) => { if (e.key === PING) { clearTimeout(t); t = setTimeout(fn, 300) } }
  window.addEventListener('storage', h)
  return () => { window.removeEventListener('storage', h); clearTimeout(t) }
}

// Errors keep the gateway's { detail: { code, message } } so pages can show the right message.
export class ApiError extends Error {
  constructor(status, code, message) {
    super(message || `${status}`)
    this.status = status
    this.code = code
  }
}

export async function request(url, options = {}) {
  const token = url.startsWith(config.gateway) ? getToken() : null
  const headers = { ...(options.headers ?? {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) }
  const res = await fetch(url, { ...options, headers })
  if (res.ok && options.method && options.method !== 'GET') ping()
  if (!res.ok) {
    let detail = null
    try { detail = (await res.json()).detail } catch { /* not JSON */ }
    throw new ApiError(res.status, detail?.code ?? `http_${res.status}`, detail?.message ?? `${res.status} ${url}`)
  }
  return JSON.parse(await res.text(), unmark)
}

// The example data is marked "[مثال]" in the backend; the site shows the names without the marker.
const unmark = (_k, v) => (typeof v === 'string' ? v.replace(/\[مثال\]\s*/g, '') : v)

export const postJson = (url, body) =>
  request(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
