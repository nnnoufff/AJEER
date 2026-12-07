// Member 3 — where the search pages get their data: the demo store (office visits) or the API.
// VITE_DEMO=true (default): demo store, no backend. VITE_DEMO=false: gateway API (MSW fixtures when VITE_MOCK=true).
// Both modes give the pages the same offer shape:
//   { car: { id, name, year, seats, price, photo, cat }, office: { id, name, area, rating, trips, terms }, days, total, inBudget }
import { useEffect, useState } from 'react'
import { companyTerms, listCompanies, searchCars } from '../api/gateway.js'

export const DEMO = (import.meta.env.VITE_DEMO ?? 'true') === 'true'

// ---------- API -> page shape ----------

// PolicyTerms (policy service) -> the short terms the pages show. Same keys as the demo store's terms.
export function termsFromPolicy(t) {
  if (!t) return null
  return {
    insurance: t.insurance_type,
    deductible: t.deductible_sar,
    dailyRate: t.daily_rate_sar,
    fuelFeeEighth: t.fuel_fee_per_eighth_sar,
    kmPerDay: t.km_limit_per_day,
    extraKm: t.extra_km_fee_sar,
    minAge: t.min_driver_age,
    earlyRefund: t.early_return_refund,
    clauses: t.clauses ?? [],
  }
}

// CarOffer (decision /search via the gateway) -> page offer. Office names come from GET /companies,
// because the search contract only carries company_id.
export function offerFromApi(o, companies = {}) {
  const c = o.car
  const co = companies[c.company_id]
  return {
    car: { id: c.car_id, name: `${c.make} ${c.model}`, year: c.year, seats: c.seats, price: c.daily_rate_sar, photo: c.photo_urls?.[0] ?? null, photos: c.photo_urls ?? [], cat: c.category, plate: c.plate },
    office: {
      id: c.company_id,
      name: co?.name ?? o.company_name,
      area: co?.city ?? '',
      rating: null,
      trips: null,
      terms: { insurance: o.insurance_type, deductible: o.deductible_sar },
    },
    days: o.days,
    total: o.total_sar,
    inBudget: o.within_budget,
  }
}

// ---------- hooks (API mode) ----------

let companiesCache = null
export function useCompanies() {
  const [companies, setCompanies] = useState(companiesCache ?? {})
  useEffect(() => {
    if (companiesCache) return
    listCompanies()
      .then((r) => { companiesCache = Object.fromEntries(r.companies.map((c) => [c.company_id, c])); setCompanies(companiesCache) })
      .catch(() => {})
  }, [])
  return companies
}

// GET /cars/search. Returns { offers, alternatives, loading, error }.
export function useApiSearch({ startAt, endAt, category, maxDailyRate, enabled = true }) {
  const companies = useCompanies()
  const [state, setState] = useState({ raw: null, loading: true, error: null })
  useEffect(() => {
    if (!enabled) return
    let live = true
    setState((s) => ({ ...s, loading: true, error: null }))
    searchCars({ startAt, endAt, category, maxDailyRate })
      .then((raw) => live && setState({ raw, loading: false, error: null }))
      .catch((error) => live && setState({ raw: null, loading: false, error }))
    return () => { live = false }
  }, [startAt, endAt, category, maxDailyRate, enabled])
  const offers = state.raw ? state.raw.offers.map((o) => offerFromApi(o, companies)) : []
  return { offers, alternatives: !!state.raw?.alternatives, loading: state.loading, error: state.error }
}

// GET /companies/{company_id}/terms (gateway, from the policy service) -> page terms.
export function useApiTerms(companyId) {
  const [terms, setTerms] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    if (!companyId) return
    companyTerms(companyId).then((t) => setTerms(termsFromPolicy(t))).catch(setError)
  }, [companyId])
  return { terms, error }
}
