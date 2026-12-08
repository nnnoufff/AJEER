// Demo-mode predictive maintenance of the oil change (VITE_DEMO): the same arithmetic as backend/gateway/app/maintenance.py, returning the
// gateway's CarMaintenance shape so the page reads demo and API data alike. Pure functions: no React, no network.
// The odometer readings and service records below are examples (the story: CAR-01's oil falls due during a request).

// Oil change interval of each real car of the demo catalog: [km, confirmed]. confirmed = the manufacturer or its regional dealer
// gives it (Lexus Saudi and Nissan Middle East 10,000; Toyota Gulf 10,000; Ford Middle East 8,000; Rolls-Royce 15,000).
// The rest follow a service indicator or have no regional figure: 10,000 as a conservative cap for a rental car.
// Brakes and tires are not here: manufacturers inspect them by condition, they give no km. Checked December 2026.
const OIL = {
  'CAR-01': [15000, true], 'CAR-03': [15000, true], 'CAR-10': [10000, true], 'CAR-11': [10000, true], 'CAR-19': [10000, true],
  'CAR-20': [10000, true], 'CAR-33': [8000, true],
}
const DEFAULT_OIL = [10000, false]
export const oilOf = (carId) => OIL[carId] ?? DEFAULT_OIL
const CRITICAL_DAYS = 7
const SOON_DAYS = 30
const DAY = 864e5
const OPEN = ['requested', 'contracted', 'active']
const ORDER = { critical: 0, soon: 1, ok: 2, unknown: 3 }

// Example state per car: odometer, km a day, and km driven since each item was serviced. A car with no entry gets a
// plausible one from its number, except CAR-19: new in the fleet, nothing recorded yet.
const STORY = {
  'CAR-01': { km: 52400, daily: 150, since: 14400 }, // Cullinan: 600 km left, then a booking that passes it
  'CAR-04': { km: 31800, daily: 180, since: 8300 },
  'CAR-07': { km: 45100, daily: 160, since: 9200 },
  'CAR-03': { km: 41200, daily: 120, since: 11500 },
  'CAR-19': { km: null, daily: 150, estimated: true, since: null },
}
const sample = (id) => {
  const n = Number(id.replace(/\D/g, '')) || 1
  return { km: 20000 + n * 1300, daily: 110 + (n * 13) % 90, since: 2000 + (n * 977) % 5000 }
}

export const statusOf = (remaining, daysLeft) => (remaining <= 0 || daysLeft <= CRITICAL_DAYS ? 'critical' : daysLeft <= SOON_DAYS ? 'soon' : 'ok')

export function due(since, daily, [interval, confirmed]) {
  const base = { item: 'oil', interval_km: interval, interval_confirmed: confirmed }
  if (since == null) return { ...base, km_since_service: null, remaining_km: null, days_left: null, status: 'unknown' }
  const remaining = interval - since
  const daysLeft = Math.max(Math.ceil(remaining / daily), 0)
  return { ...base, km_since_service: since, remaining_km: remaining, days_left: daysLeft, status: statusOf(remaining, daysLeft) }
}

// The first upcoming booking after which an item would be past its limit. A km package drives its own km; by the day, the daily use.
export function findConflict(items, daily, bookings, now) {
  const upcoming = bookings.filter((b) => new Date(b.end) > now).sort((a, b) => new Date(a.start) - new Date(b.start))
  for (const b of upcoming) {
    const startsIn = Math.max(Math.ceil((new Date(b.start) - now) / DAY), 0)
    const expected = b.kmPackage ?? daily * Math.max(Math.ceil((new Date(b.end) - new Date(b.start)) / DAY), 1)
    for (const it of items) {
      if (it.remaining_km != null && it.remaining_km - daily * startsIn < expected) {
        return { rental_id: b.id, item: it.item, starts_in_days: startsIn, expected_km: expected, estimated: b.kmPackage == null }
      }
    }
  }
  return null
}

// recorded: { [carId]: { [item]: odometer km at the service the office just recorded } }
export function demoMaintenance(cars, bookings, recorded = {}, now = new Date()) {
  const rows = cars.map((c) => {
    const st = STORY[c.id] ?? sample(c.id)
    const mine = bookings.filter((b) => b.car === c.id && OPEN.includes(b.status))
    const rec = recorded[c.id] ?? {}
    const cur = st.km ?? (Object.keys(rec).length ? Math.max(...Object.values(rec)) : null) // a new car's first record is its first reading
    const since = rec.oil != null && cur != null ? Math.max(cur - rec.oil, 0) : st.since ?? null
    const items = [due(cur == null ? null : since, st.daily, oilOf(c.id))]
    const known = items.filter((i) => i.status !== 'unknown')
    const worst = known.map((i) => i.status).sort((a, b) => ORDER[a] - ORDER[b])[0] ?? 'unknown'
    return { car_id: c.id, name: c.name, current_km: cur, daily_km: st.daily, daily_km_estimated: !!st.estimated, status: worst, items, conflict: findConflict(known, st.daily, mine, now) }
  })
  return rows.sort((a, b) => ORDER[a.status] - ORDER[b.status] || a.car_id.localeCompare(b.car_id))
}
