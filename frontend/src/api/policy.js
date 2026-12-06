// Member 2 — matches contracts/ajeer_contracts/policy.py
// Errors: the policy service answers {"detail": {"code", "message"}}; calls throw PolicyApiError with that code.
import { config } from './config.js'

export class PolicyApiError extends Error {
  constructor(status, code, message) {
    super(message || code)
    this.status = status
    this.code = code
  }
}

async function call(url, options) {
  let res
  try {
    res = await fetch(url, options)
  } catch {
    throw new PolicyApiError(0, 'network', 'Network error')
  }
  if (!res.ok) {
    let code = `http_${res.status}`
    let message = res.statusText
    try {
      const body = await res.json()
      if (body?.detail?.code) ({ code, message } = body.detail)
    } catch { /* not JSON */ }
    throw new PolicyApiError(res.status, code, message)
  }
  return res.json()
}

// POST /policies (multipart: company_id, file) -> UploadPolicyResponse
export function uploadPolicy(companyId, file) {
  const form = new FormData()
  form.append('company_id', companyId)
  form.append('file', file)
  return call(`${config.policy}/policies`, { method: 'POST', body: form })
}

// GET /terms/{company_id} -> PolicyTerms
export const getTerms = (companyId) => call(`${config.policy}/terms/${encodeURIComponent(companyId)}`)

// POST /search (SearchRequest) -> SearchResponse
export const searchPolicy = (companyId, question, topK = 3) =>
  call(`${config.policy}/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ company_id: companyId, question, top_k: topK }),
  })
