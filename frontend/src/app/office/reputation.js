// Member 4 — renter reputation for the office: the level and the facts behind it (GET .../renters/{id}/reputation).
// The gateway sends counts only; the wording lives here. Demo mode reads demo/reputation.js, API mode the gateway.
import { useEffect, useState } from 'react'
import { config } from '../../api/config.js'
import { renterReputation } from '../../api/gateway.js'
import { DEMO_REPUTATION } from '../../demo/reputation.js'

export const LEVEL = {
  new: { label: 'عميل جديد', tone: 'info' },
  trusted: { label: 'موثوق', tone: 'ok' },
  watch: { label: 'يحتاج انتباه', tone: 'warn' },
}

// The facts in words, problems first. Nothing is said about a renter who has none.
export function reasons(r) {
  const of = r.completed_rentals
  const out = []
  if (r.late_returns) out.push(`تأخر في التسليم ${r.late_returns} من ${of}`)
  if (r.damaged_rentals) out.push(`أضرار مؤكدة في ${r.damaged_rentals} من ${of}`)
  if (r.fee_rentals) out.push(`رسوم إضافية في ${r.fee_rentals} من ${of}`)
  if (r.cancellations) out.push(`ألغى ${r.cancellations} حجز`)
  if (!out.length) out.push(of ? 'ما فيه تأخير ولا أضرار ولا رسوم' : 'أول حجز له، ما عنده سجل بعد')
  return of ? [`${of} إيجار مكتمل`, ...out] : out
}

const cache = new Map()

// null while loading or when the office may not see it (a renter who never booked with this office).
export function useReputation(companyId, renterId) {
  const key = `${companyId}/${renterId}`
  const [rep, setRep] = useState(() => (config.demo ? DEMO_REPUTATION[renterId] ?? null : cache.get(key) ?? null))
  useEffect(() => {
    if (config.demo || !companyId || !renterId) return undefined
    if (cache.has(key)) { setRep(cache.get(key)); return undefined }
    let live = true
    renterReputation(companyId, renterId)
      .then((r) => { cache.set(key, r); if (live) setRep(r) })
      .catch(() => {})
    return () => { live = false }
  }, [key, companyId, renterId])
  return rep
}
