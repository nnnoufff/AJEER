// Member 4 — suggested deposit for a booking request: the car class's base, moved by the renter's reputation level.
// Advice for the office (the MVP holds no deposit yet). Demo mode computes it here with the gateway's rules
// (backend/gateway/app/deposit.py), API mode reads GET /companies/{id}/rentals/{id}/deposit.
import { useEffect, useState } from 'react'
import { config } from '../../api/config.js'
import { depositSuggestion } from '../../api/gateway.js'
import { DEMO_REPUTATION } from '../../demo/reputation.js'

const BASE = { sedan: 1500, family: 2000, suv: 3000 }
const PCT = { trusted: -30, new: 0, watch: 50 }
const STEP = 50
const round = (x) => Math.round(x / STEP) * STEP

export function demoDeposit(rentalId, renterId, category) {
  const level = DEMO_REPUTATION[renterId]?.level ?? 'new'
  const base = BASE[category] ?? BASE.sedan
  const suggested = round((base * (100 + PCT[level])) / 100)
  return { rental_id: rentalId, renter_id: renterId, category, level, base_sar: base, adjustment_pct: PCT[level], adjustment_sar: suggested - base,
    suggested_sar: suggested, min_sar: round(base * 0.5), max_sar: round(base * 2) }
}

const cache = new Map()

// null while loading (API mode).
export function useDeposit(companyId, booking) {
  const key = `${companyId}/${booking.id}`
  const [dep, setDep] = useState(() => (config.demo ? demoDeposit(booking.id, booking.renterId, booking.carObj?.cat) : cache.get(key) ?? null))
  useEffect(() => {
    if (config.demo || !companyId) return undefined
    if (cache.has(key)) { setDep(cache.get(key)); return undefined }
    let live = true
    depositSuggestion(companyId, booking.id).then((d) => { cache.set(key, d); if (live) setDep(d) }).catch(() => {})
    return () => { live = false }
  }, [key, companyId, booking.id])
  return dep
}
