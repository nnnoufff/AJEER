// Member 4 — the office pages' data from the gateway (VITE_DEMO=false). One shared store for the layout and
// the pages, converted to the shape the demo store gives them, so the pages work the same in both modes.
import { useEffect, useSyncExternalStore } from 'react'
import { acceptRental, addCar as apiAddCar, companyCars, companyRentals, getReport, receiveCar, rejectRental,
  setCarStatus as apiSetCarStatus } from '../../api/gateway.js'

// Gateway Car -> page car. The gateway keeps no photo or odometer for a car yet.
export const carFromApi = (c) => ({
  id: c.car_id, office: c.company_id, name: `${c.make} ${c.model}`.trim(), make: c.make, model: c.model, year: c.year,
  cat: c.category, seats: c.seats, price: c.daily_rate_sar, plate: c.plate, photo: null, status: c.status, km: null,
})

// Gateway Rental -> page booking.
export const bookingFromApi = (r, car, report) => ({
  id: r.rental_id, car: r.car_id, carObj: car ?? { id: r.car_id, name: `${r.car_make} ${r.car_model}`, plate: r.plate, photo: null },
  renter: r.renter_name, renterId: r.renter_id, phone: '', start: r.start_at, end: r.end_at, status: r.status,
  paid: r.status !== 'rejected', rent: r.total_sar, tajeer: r.tajeer_contract_no,
  returnSubmitted: r.odometer_km != null,
  ret: { km: r.odometer_km, fuel: r.fuel_eighths, receivedAt: r.received_at },
  report: report ? { ...report, damages: report.damages.map((d) => ({ ...d, state: d.status })) } : null,
  api: r,
})

let state = { companyId: null, cars: [], bookings: [], loading: true, error: null, busy: null }
const listeners = new Set()
const set = (patch) => { state = { ...state, ...patch }; listeners.forEach((l) => l()) }
const subscribe = (l) => { listeners.add(l); return () => listeners.delete(l) }

export async function loadOffice(companyId) {
  if (!companyId) return
  set({ companyId, loading: state.companyId !== companyId || state.loading, error: null })
  try {
    const [{ cars }, { rentals }] = await Promise.all([companyCars(companyId), companyRentals(companyId)])
    const byId = Object.fromEntries(cars.map((c) => [c.car_id, carFromApi(c)]))
    // A report exists once the office received the car.
    const reports = await Promise.all(rentals.map((r) => (['returned', 'closed'].includes(r.status)
      ? getReport(r.rental_id).catch(() => null) : null)))
    set({ cars: Object.values(byId), bookings: rentals.map((r, i) => bookingFromApi(r, byId[r.car_id], reports[i])), loading: false })
  } catch (error) {
    set({ loading: false, error })
  }
}

// Runs a gateway call, then reloads. Shows a toast with the result or the gateway's error.
async function run(label, call, toast, ok) {
  set({ busy: label })
  try {
    const out = await call()
    if (ok) toast(ok)
    await loadOffice(state.companyId)
    return out
  } catch (e) {
    toast(ERRORS[e.code] ?? 'ما تم الطلب. حاول مرة ثانية.')
    throw e
  } finally {
    set({ busy: null })
  }
}

const ERRORS = {
  not_logged_in: 'انتهت الجلسة. سجّل دخول مرة ثانية.',
  session_expired: 'انتهت الجلسة. سجّل دخول مرة ثانية.',
  other_office: 'هذا الحجز لمكتب ثاني.',
  plate_taken: 'فيه سيارة بنفس اللوحة.',
  return_not_sent: 'العميل للحين ما أرسل صور التسليم والعداد.',
  return_photos_missing: 'صور التسليم ناقصة. العميل لازم يصوّر الثمان زوايا.',
  invalid_transition: 'ما يصير هالإجراء في حالة الحجز الحالية.',
  review_incomplete: 'أكّد أو ارفض كل ملاحظة، وأدخل تكلفة كل ضرر مؤكد.',
  repair_cost_missing: 'أدخل تكلفة الإصلاح من فاتورة الورشة.',
  photo_tampered: 'صورة هالضرر ما اجتازت فحص التوثيق، فما ينحسب.',
  'vision_unreachable': 'خدمة فحص الصور ما ترد الحين. حاول بعد شوي.',
  'decision_unreachable': 'خدمة الحساب ما ترد الحين. حاول بعد شوي.',
  'policy_policy_not_found': 'المكتب ما رفع وثيقة شروطه.',
}
export const errorMessage = (e) => ERRORS[e?.code] ?? 'ما تم الطلب. حاول مرة ثانية.'

export function useOfficeApi(companyId, toast) {
  const s = useSyncExternalStore(subscribe, () => state)
  useEffect(() => { if (companyId && companyId !== state.companyId) loadOffice(companyId) }, [companyId])
  const reload = () => loadOffice(companyId)
  return {
    ...s,
    reload,
    accept: (id) => run('accept', () => acceptRental(id), toast, 'تم القبول، وتصدّر عقد تأجير'),
    reject: (id) => run('reject', () => rejectRental(id), toast, 'تم الرفض، ورجع المبلغ للعميل'),
    // Builds the return report (vision compare + fees): can take several seconds.
    receive: (id) => run('receive', () => receiveCar(id), toast, 'تم الاستلام. التقرير جاهز للمراجعة'),
    addCar: (c) => {
      const [make, ...model] = c.name.trim().split(/\s+/)
      return run('addCar', () => apiAddCar(companyId, { car_id: '', company_id: companyId, make, model: model.join(' ') || make,
        year: c.year, plate: c.plate.trim(), category: c.cat, seats: c.seats, daily_rate_sar: c.price, status: 'available' }),
      toast, 'انضافت السيارة للأسطول')
    },
    setCarStatus: (id, status) => run('carStatus', () => apiSetCarStatus(id, status), toast),
    setPrice: null, // the gateway has no route to change a car's price yet
  }
}
