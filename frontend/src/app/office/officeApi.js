// Member 4 — the office pages' data from the gateway (VITE_DEMO=false). One shared store for the layout and
// the pages, converted to the shape the demo store gives them, so the pages work the same in both modes.
import { useEffect, useSyncExternalStore } from 'react'
import { onPing } from '../../api/config.js'
import { acceptRental, addCar as apiAddCar, addCarPhoto, approveExtension, companyCars, companyRentals, getReport,
  officeCancel, officeDashboard, officeIncome, receiveCar, rejectExtension, rejectRental, removeCarPhoto,
  setCarStatus as apiSetCarStatus } from '../../api/gateway.js'

// Gateway Car -> page car. Photos are the office's uploads (the first is the cover). No odometer per car yet.
export const carFromApi = (c) => ({
  id: c.car_id, office: c.company_id, name: `${c.make} ${c.model}`.trim(), make: c.make, model: c.model, year: c.year,
  cat: c.category, seats: c.seats, price: c.daily_rate_sar, plate: c.plate, photo: c.photo_urls?.[0] ?? null,
  photos: c.photo_urls ?? [], status: c.status, km: null,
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

let state = { companyId: null, cars: [], bookings: [], extensions: [], income: null, loading: true, error: null, busy: null }
const listeners = new Set()
const set = (patch) => { state = { ...state, ...patch }; listeners.forEach((l) => l()) }
const subscribe = (l) => { listeners.add(l); return () => listeners.delete(l) }

// What the office screens show depends on this: the bookings (status, return time, odometer), the extension requests and
// the report status of the cars that came back. The background refresh fetches only these (3 light calls) and does the
// full load (cars, income, every report) only when they changed.
const sigOf = (rentals, exts, reps) => JSON.stringify([rentals.map((r) => [r.rental_id, r.status, r.end_at, r.odometer_km]), exts.map((e) => e.extension_id), reps])
let lastSig = ''
let refreshing = false

// quiet: a background refresh: no loading flag, and a failed refresh keeps what is on screen.
export async function loadOffice(companyId, quiet = false) {
  if (!companyId) return
  if (quiet) {
    if (refreshing || state.companyId !== companyId) return
    refreshing = true
    try {
      const [{ rentals }, dash] = await Promise.all([companyRentals(companyId), officeDashboard(companyId).catch(() => null)])
      const reps = await Promise.all(rentals.filter((r) => r.status === 'returned')
        .map((r) => getReport(r.rental_id).then((x) => `${r.rental_id}:${x.status}`).catch(() => '')))
      if (!dash || sigOf(rentals, dash.extensions ?? [], reps) === lastSig) return
    } catch {
      return
    } finally {
      refreshing = false
    }
  } else {
    set({ companyId, loading: state.companyId !== companyId || state.loading, error: null })
  }
  try {
    const [{ cars }, { rentals }, dash, income] = await Promise.all([companyCars(companyId), companyRentals(companyId),
      officeDashboard(companyId).catch(() => ({ extensions: [] })), officeIncome(companyId).catch(() => null)])
    const byId = Object.fromEntries(cars.map((c) => [c.car_id, carFromApi(c)]))
    // A report exists once the office received the car.
    const reports = await Promise.all(rentals.map((r) => (['returned', 'closed'].includes(r.status)
      ? getReport(r.rental_id).catch(() => null) : null)))
    lastSig = sigOf(rentals, dash.extensions ?? [], rentals.flatMap((r, i) => (r.status === 'returned' && reports[i] ? [`${r.rental_id}:${reports[i].status}`] : [])))
    set({ cars: Object.values(byId), bookings: rentals.map((r, i) => bookingFromApi(r, byId[r.car_id], reports[i])),
      extensions: dash.extensions ?? [], income, loading: false })
  } catch (error) {
    if (!quiet) set({ loading: false, error })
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
  car_unavailable: 'السيارة انحجزت لعميل ثاني بهالأيام: ارفض الطلب.',
  extension_closed: 'الطلب انرد عليه من قبل.',
  not_extendable: 'الحجز ما عاد يقبل تمديد.',
  bad_image: 'الملف لازم يكون صورة JPEG أو PNG أو WebP.',
  photo_too_large: 'الصورة أكبر من 15 ميجا.',
  too_many_photos: 'الحد 6 صور للسيارة. احذف وحدة أول.',
}
export const errorMessage = (e) => ERRORS[e?.code] ?? 'ما تم الطلب. حاول مرة ثانية.'

export function useOfficeApi(companyId, toast) {
  const s = useSyncExternalStore(subscribe, () => state)
  useEffect(() => { if (companyId && companyId !== state.companyId) loadOffice(companyId) }, [companyId])
  const reload = () => loadOffice(companyId)
  // New requests and changes made from the renter's tab show up without reloading the page: every few seconds while
  // the tab is visible, and right away when the office comes back to it. Not while an action is running.
  useEffect(() => {
    if (!companyId) return undefined
    const tick = () => { if (!document.hidden && !state.busy) loadOffice(companyId, true) }
    const t = setInterval(tick, 3000)
    // The renter's tab changed something: refresh now, even if this tab is in the background.
    const off = onPing(() => { if (!state.busy) { loadOffice(companyId, true); setTimeout(() => loadOffice(companyId, true), 2500) } })
    document.addEventListener('visibilitychange', tick)
    window.addEventListener('focus', tick)
    return () => { clearInterval(t); off(); document.removeEventListener('visibilitychange', tick); window.removeEventListener('focus', tick) }
  }, [companyId])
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
    setPrice: null, // the price is fixed once the car is added
    approveExtension: (id) => run('extension', () => approveExtension(id), toast, 'تم التمديد، وتغيّر موعد الإرجاع'),
    rejectExtension: (id) => run('extension', () => rejectExtension(id), toast, 'رفضت التمديد، ورجع المبلغ للعميل'),
    officeCancel: (id, reason) => run('cancel', () => officeCancel(id, reason), toast, 'ألغيت الحجز، ورجع المبلغ للعميل'),
    addCarPhoto: (carId, file) => run('photo', () => addCarPhoto(carId, file), toast, 'انضافت الصورة'),
    removeCarPhoto: (carId, url) => run('photo', () => removeCarPhoto(carId, url), toast, 'انشالت الصورة'),
  }
}
