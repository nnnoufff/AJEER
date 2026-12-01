// Member 2 — matches contracts/ajeer_contracts/policy.py
import { config, request, postJson } from './config.js'

export function uploadPolicy(officeId, file) {
  const form = new FormData()
  form.append('office_id', officeId)
  form.append('file', file)
  return request(`${config.policy}/policies`, { method: 'POST', body: form })
}

export const getTerms = (officeId) => request(`${config.policy}/terms/${officeId}`)

export const searchPolicy = (officeId, question, topK = 3) =>
  postJson(`${config.policy}/search`, { office_id: officeId, question, top_k: topK })
