// Member 2 — matches contracts/ajeer_contracts/policy.py
import { config, request, postJson } from './config.js'

export function uploadPolicy(companyId, file) {
  const form = new FormData()
  form.append('company_id', companyId)
  form.append('file', file)
  return request(`${config.policy}/policies`, { method: 'POST', body: form })
}

export const getTerms = (companyId) => request(`${config.policy}/terms/${companyId}`)

export const searchPolicy = (companyId, question, topK = 3) =>
  postJson(`${config.policy}/search`, { company_id: companyId, question, top_k: topK })
