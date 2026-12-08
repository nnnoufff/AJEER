// Member 4 — predictive maintenance for the office: the numbers and the words. Demo mode computes it from the demo
// bookings (demo/maintenance.js), API mode reads GET /companies/{id}/maintenance. Both give the same shape.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { config } from '../../api/config.js'
import { companyMaintenance, recordService } from '../../api/gateway.js'
import { demoMaintenance } from '../../demo/maintenance.js'
import { num } from '../../demo/logic.js'

export const ITEM = { oil: 'تغيير الزيت' }
export const STATUS = {
  critical: { label: 'حرجة', tone: 'bad', bar: 'var(--bad)' },
  soon: { label: 'قريبًا', tone: 'warn', bar: 'var(--accent)' },
  ok: { label: 'سليمة', tone: 'ok', bar: 'var(--ok)' },
  unknown: { label: 'بدون سجل', tone: 'info', bar: 'var(--line)' },
}

// The item that falls due first: today only the oil change is predicted (brakes and tires have no manufacturer interval in km).
export const nearest = (car) => car.items
  .filter((i) => i.status !== 'unknown')
  .sort((a, b) => a.days_left - b.days_left || a.remaining_km - b.remaining_km)[0] ?? null

// "every 10,000 km, confirmed by the manufacturer" or "estimated".
export const intervalNote = (i) => `كل ${num(i.interval_km)} كم · ${i.interval_confirmed ? 'من الشركة المصنعة' : 'تقديرية'}`

export const inDays = (n) => (n <= 0 ? 'اليوم' : n === 1 ? 'بعد يوم' : n === 2 ? 'بعد يومين' : `بعد ${n} أيام`)

// "Camry needs an oil change in 6 days and has booking R-0431 starting in 4 days": the clash in one sentence + how it was worked out.
export function clashText(car) {
  const c = car.conflict
  if (!c) return null
  const it = car.items.find((i) => i.item === c.item)
  const left = it.remaining_km <= 0
    ? `${ITEM[c.item]} تجاوزت حدها بـ ${num(-it.remaining_km)} كم`
    : `${ITEM[c.item]} تستحق ${inDays(it.days_left)} (متبقي ${num(it.remaining_km)} كم)`
  return {
    head: `${car.name}: ${left}، وعليها حجز ${c.rental_id} يبدأ ${c.starts_in_days <= 0 ? 'اليوم' : inDays(c.starts_in_days)}.`,
    how: `${c.estimated ? 'الحجز باليوم، فالمسافة تقديرية من متوسط استخدام السيارة' : 'حجز بباقة كيلومترات'}: نحو ${num(c.expected_km)} كم أثناء الحجز، وهذا يتجاوز المتبقي.`,
  }
}

const fromApi = (m) => ({ ...m, name: `${m.make} ${m.model}`.trim() })

// cars and bookings come from useOffice() (demo store or gateway). setStatus: the office's own car status call.
export function useMaintenance(officeId, cars, bookings) {
  const [recorded, setRecorded] = useState({}) // demo: services the office recorded in this visit
  const [api, setApi] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(() => (config.demo || !officeId ? Promise.resolve() : companyMaintenance(officeId)
    .then((r) => { setApi(r.cars.map(fromApi)); setError(null) }).catch(setError)), [officeId])
  useEffect(() => { load() }, [load])

  const demo = useMemo(() => (config.demo ? demoMaintenance(cars, bookings, recorded) : null), [cars, bookings, recorded])
  const record = async (carId, item, km) => {
    if (config.demo) { setRecorded((r) => ({ ...r, [carId]: { ...r[carId], [item]: km } })); return }
    await recordService(carId, item, km)
    await load()
  }
  return { rows: config.demo ? demo : api, loading: !config.demo && !api && !error, error, record }
}
