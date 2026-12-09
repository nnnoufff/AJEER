// Member 4 — date helpers for the date inputs (YYYY-MM-DD, pickup and return at 10:00).
const pad = (n) => String(n).padStart(2, '0')
export const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
export const plus = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return ymd(d) }
export const toIso = (s, hour = 10) => { const [y, m, d] = s.split('-').map(Number); return new Date(y, m - 1, d, hour).toISOString() }
export const DEFAULT_FROM = () => plus(0) // today: the pickup opens on the start day, so a booking from today can be picked up right away
export const DEFAULT_TO = () => plus(4)
