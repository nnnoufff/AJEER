const env = import.meta.env

export const config = {
  mock: (env.VITE_MOCK ?? 'true') === 'true',
  gateway: env.VITE_GATEWAY_URL ?? 'http://localhost:8000',
  vision: env.VITE_VISION_URL ?? 'http://localhost:8001',
  policy: env.VITE_POLICY_URL ?? 'http://localhost:8002',
  decision: env.VITE_DECISION_URL ?? 'http://localhost:8003',
}

export async function request(url, options = {}) {
  const res = await fetch(url, options)
  if (!res.ok) throw new Error(`${res.status} ${url}`)
  return res.json()
}

export const postJson = (url, body) =>
  request(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
