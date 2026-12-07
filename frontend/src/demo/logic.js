// Member 4 — demo logic that mirrors the backend rules (decision: Hassan, gateway lifecycle: Nouf).
// Pure functions: no React, no network.
import { CARS, OFFICES } from './data.js'

const HOUR = 36e5
const DAY = 864e5

export const officeOf = (id) => OFFICES.find((o) => o.id === id)
export const sar = (n) => `${Math.round(n).toLocaleString('en-US')} ريال`
export const num = (n) => Math.round(n).toLocaleString('en-US')

const dateFmt = new Intl.DateTimeFormat('ar-SA-u-ca-gregory-nu-latn', { day: 'numeric', month: 'short' })
const timeFmt = new Intl.DateTimeFormat('ar-SA-u-ca-gregory-nu-latn', { hour: 'numeric', minute: '2-digit' })
const longFmt = new Intl.DateTimeFormat('ar-SA-u-ca-gregory-nu-latn', { weekday: 'long', day: 'numeric', month: 'long' })
export const fDate = (iso) => dateFmt.format(new Date(iso))
export const fTime = (iso) => timeFmt.format(new Date(iso))
export const fLong = (iso) => longFmt.format(new Date(iso))
export const fRange = (a, b) => `${fDate(a)} – ${fDate(b)}`

export const days = (start, end) => Math.max(1, Math.ceil((new Date(end) - new Date(start)) / DAY))
export const sameDay = (iso, ref = new Date()) => new Date(iso).toDateString() === ref.toDateString()

export const INSURANCE = { comprehensive: 'تأمين شامل', third_party: 'ضد الغير' }
export const insuranceLine = (t) => (t.insurance === 'comprehensive' ? `شامل · التحمّل ${num(t.deductible)}` : 'ضد الغير')

// ---------- Search (decision /search) ----------
const BLOCKING = ['requested', 'contracted', 'active']
// Never offered to renters: in maintenance, or back from a rental and not yet cleared by the office (same as the gateway).
export const HIDDEN_FROM_RENTERS = ['maintenance', 'awaiting_review']

export function isAvailable(carId, start, end, bookings) {
  const a = new Date(start)
  const b = new Date(end)
  return !bookings.some((r) => r.car === carId && BLOCKING.includes(r.status) && new Date(r.start) < b && new Date(r.end) > a)
}

export function search({ cars, bookings, start, end, cat, budget }) {
  const n = days(start, end)
  const open = cars.filter((c) => !HIDDEN_FROM_RENTERS.includes(c.status) && isAvailable(c.id, start, end, bookings))
  const offer = (c) => ({ car: c, office: officeOf(c.office), days: n, total: c.price * n, inBudget: !budget || c.price <= budget })
  const match = open.filter((c) => (!cat || c.cat === cat) && (!budget || c.price <= budget)).map(offer).sort((x, y) => x.car.price - y.car.price)
  if (match.length) return { offers: match, alternatives: false }
  // Nothing fits: same category over budget first, then other categories within budget, cheapest first.
  const sameCat = open.filter((c) => !cat || c.cat === cat).map(offer).sort((x, y) => x.car.price - y.car.price)
  const inBudget = open.filter((c) => (!budget || c.price <= budget) && !sameCat.some((o) => o.car.id === c.id)).map(offer).sort((x, y) => x.car.price - y.car.price)
  return { offers: [...sameCat, ...inBudget].slice(0, 6), alternatives: true }
}

// ---------- Liability (decision /decide, rules R1–R5) ----------
// AJEER never estimates a repair cost: the office enters it. The contract caps the renter's share.
export function liability(damage, terms, cost) {
  if (damage.state === 'pre_existing') return { rule: 'R1', payer: 'office', amount: 0, note: 'موجود من الاستلام' }
  if (damage.state === 'rejected') return { rule: '—', payer: 'office', amount: 0, note: 'رفضه المكتب' }
  if (damage.state === 'needs_confirmation') return { rule: '—', payer: null, amount: 0, note: 'بانتظار تأكيد المكتب' }
  const cap = terms.insurance === 'comprehensive' ? terms.deductible : null
  if (cost == null) return { rule: cap ? 'R4' : 'R5', payer: 'renter', amount: null, cap, clause: terms.clauses.damage, note: 'بانتظار تكلفة الإصلاح' }
  const amount = cap == null ? cost : Math.min(cost, cap)
  return { rule: cap ? 'R4' : 'R5', payer: 'renter', amount, cap, insurer: cap ? Math.max(0, cost - cap) : 0, clause: terms.clauses.damage }
}

// ---------- Fees (decision /fees) ----------
export function fees(booking, car, terms) {
  const out = []
  const ret = booking.ret
  if (!ret) return out
  const lateH = Math.ceil((new Date(ret.receivedAt) - new Date(booking.end)) / HOUR)
  if (lateH > 0) out.push({ id: 'late', label: `تأخير ${lateH} ${lateH === 1 ? 'ساعة' : lateH === 2 ? 'ساعتين' : 'ساعات'}`, amount: Math.min(lateH * terms.lateFeeHour, car.price), clause: terms.clauses.late })
  const missing = 8 - ret.fuel
  if (missing > 0) out.push({ id: 'fuel', label: `وقود ناقص ${missing}/8`, amount: missing * terms.fuelFeeEighth, clause: terms.clauses.fuel })
  const driven = ret.km - (booking.pickup?.km ?? ret.km)
  const extra = driven - terms.kmPerDay * days(booking.start, booking.end)
  if (extra > 0) out.push({ id: 'km', label: `${num(extra)} كم زيادة`, amount: extra * terms.extraKm, clause: terms.clauses.km })
  return out
}

export function reportOf(booking) {
  if (!booking.report) return null
  const car = CARS_BY_ID(booking.car)
  const terms = officeOf(car.office).terms
  const damages = booking.report.damages.map((d) => ({ ...d, decision: liability(d, terms, d.cost) }))
  const feeItems = fees(booking, car, terms)
  const total = damages.reduce((s, d) => s + (d.decision.amount || 0), 0) + feeItems.reduce((s, f) => s + f.amount, 0)
  const ready = damages.every((d) => d.state !== 'needs_confirmation' && !(d.decision.payer === 'renter' && d.decision.amount == null))
  return { ...booking.report, damages, fees: feeItems, total, ready, terms }
}

let carIndex = null
export function setCarIndex(cars) { carIndex = Object.fromEntries(cars.map((c) => [c.id, c])) }
export const CARS_BY_ID = (id) => (carIndex ?? Object.fromEntries(CARS.map((c) => [c.id, c])))[id]

// ---------- Labels ----------
export const STATUS = {
  requested: { label: 'بانتظار المكتب', tone: 'warn' },
  rejected: { label: 'مرفوض', tone: 'bad' },
  cancelled: { label: 'ملغي', tone: '' },
  contracted: { label: 'مؤكد', tone: 'ok' },
  active: { label: 'نشط', tone: 'info' },
  returned: { label: 'تم الإرجاع', tone: 'warn' },
  closed: { label: 'مقفل', tone: '' },
}
export const REPORT_STATUS = {
  awaiting_office_review: { label: 'بانتظار مراجعة المكتب', tone: 'warn' },
  awaiting_renter: { label: 'بانتظار موافقتك', tone: 'info' },
  disputed: { label: 'معترض عليه', tone: 'bad' },
  closed: { label: 'مقفل', tone: '' },
}
// The same statuses in the office's words.
export const OFFICE_REPORT_STATUS = { ...REPORT_STATUS, awaiting_renter: { label: 'بانتظار العميل', tone: 'info' } }
export const CAR_STATUS = {
  available: { label: 'متاحة', tone: 'ok' },
  rented: { label: 'مؤجرة', tone: 'info' },
  awaiting_review: { label: 'بانتظار المراجعة', tone: 'warn' },
  maintenance: { label: 'صيانة', tone: 'bad' },
}
export const DAMAGE_STATE = {
  new: { label: 'جديد', tone: 'bad' },
  pre_existing: { label: 'سابق', tone: '' },
  needs_confirmation: { label: 'يحتاج تأكيد', tone: 'warn' },
  confirmed: { label: 'مؤكد', tone: 'bad' },
  rejected: { label: 'مرفوض', tone: '' },
}
// Renter-facing progress: 5 steps.
export const JOURNEY = ['الطلب', 'التأكيد', 'الاستلام', 'الإرجاع', 'الإقفال']
export function journeyStep(b) {
  return { requested: 0, rejected: 0, cancelled: 0, contracted: 1, active: 2, returned: 3, closed: 4 }[b.status]
}
