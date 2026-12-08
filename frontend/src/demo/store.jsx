// Member 4 — demo store: one shared state for the renter and office views, saved in localStorage.
// Every action mirrors a gateway route (see contracts/ajeer_contracts/gateway.py).
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { CARS, DMG, OFFICE_USER, RENTER, seedBookings } from './data.js'
import { setCarIndex } from './logic.js'
import { config, getToken, setToken } from '../api/config.js'

const KEY = 'ajeer-demo-v2' // cars, bookings and the counter: shared by every tab (localStorage)
const SESSION_KEY = 'ajeer-session-v1' // who is signed in: per tab (sessionStorage), so two tabs can be two different users
const Ctx = createContext(null)

const fresh = () => ({ session: null, cars: CARS, bookings: seedBookings(), seq: 500 })

const persisted = (s) => ({ cars: s.cars, bookings: s.bookings, seq: s.seq })

function loadSession() {
  try {
    const session = JSON.parse(sessionStorage.getItem(SESSION_KEY))
    // Real site: a saved session without a login token is left over; sign it out.
    if (!config.demo && session && !getToken()) return null
    if (session?.name) session.name = session.name.replace(/\[مثال\]\s*/g, '')
    return session ?? null
  } catch {
    return null
  }
}

function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY))
    if (s?.bookings && s?.cars) return { ...persisted(s), session: loadSession() }
  } catch { /* ignore */ }
  return { ...fresh(), session: loadSession() }
}

export function DemoProvider({ children }) {
  const [state, setState] = useState(load)
  const [toasts, setToasts] = useState([])
  const ref = useRef(state)
  ref.current = state

  useEffect(() => {
    localStorage.setItem(KEY, JSON.stringify(persisted(state)))
    try {
      if (state.session) sessionStorage.setItem(SESSION_KEY, JSON.stringify(state.session))
      else sessionStorage.removeItem(SESSION_KEY)
    } catch { /* storage full or blocked: the session lives in memory only */ }
    setCarIndex(state.cars)
  }, [state])

  // Another tab changed the bookings or cars (e.g. the renter booked, the office tab is open): take them, keep this tab's session.
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key !== KEY || !e.newValue) return
      try {
        const s = JSON.parse(e.newValue)
        if (s?.bookings && s?.cars) setState((cur) => ({ ...persisted(s), session: cur.session }))
      } catch { /* ignore */ }
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const toast = useCallback((text) => {
    const id = Math.random()
    setToasts((t) => [...t, { id, text }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3200)
  }, [])

  const actions = useMemo(() => {
    const patch = (id, fn) => setState((s) => ({ ...s, bookings: s.bookings.map((b) => (b.id === id ? fn(b) : b)) }))
    const carPatch = (id, fn) => setState((s) => ({ ...s, cars: s.cars.map((c) => (c.id === id ? fn(c) : c)) }))
    const carOfBooking = (s, id) => s.bookings.find((b) => b.id === id)?.car
    return {
      // user: the gateway's LoginResponse (API mode), plus officeName and city for an office; without it, the demo accounts
      login: (role, user = null) => setState((s) => ({
        ...s,
        session: user
          ? { role, id: user.user_id, name: user.name,
              ...(user.company_id ? { office: user.company_id, officeName: user.officeName, city: user.city } : {}) }
          : role === 'office' ? { role, ...OFFICE_USER } : { role, ...RENTER },
      })),
      logout: () => { setToken(null); setState((s) => ({ ...s, session: null })) },
      reset: () => { localStorage.removeItem(KEY); setState((s) => ({ ...fresh(), session: s.session })) },

      // Renter: POST /rentals + POST /payments (booking) -> requested
      book: (carId, start, end) => {
        const id = `R-0${ref.current.seq}`
        const b = { id, car: carId, renter: RENTER.name, renterId: RENTER.id, phone: RENTER.phone, start, end, status: 'requested', paid: true, created: new Date().toISOString() }
        setState((s) => ({ ...s, seq: s.seq + 1, bookings: [b, ...s.bookings] }))
        return id
      },
      // Office: accept (Tajeer contract, mocked) or reject (refund)
      accept: (id) => { patch(id, (b) => ({ ...b, status: 'contracted', tajeer: `TJ-MOCK-${id.replace(/\D/g, '').padStart(6, '0')}` })); toast('تم القبول، وتصدّر عقد تأجير') },
      reject: (id) => { patch(id, (b) => ({ ...b, status: 'rejected' })); toast('تم الرفض، ورجع المبلغ للعميل') },
      // Renter: cancel before the office accepts -> cancelled, full refund
      cancel: (id) => { patch(id, (b) => (b.status === 'requested' ? { ...b, status: 'cancelled' } : b)); toast('ألغيت الطلب، ويرجع لك المبلغ كامل') },

      // Renter: pickup photos done + acknowledged -> active
      acknowledgePickup: (id) => {
        setState((s) => {
          const carId = carOfBooking(s, id)
          const car = s.cars.find((c) => c.id === carId)
          return {
            ...s,
            cars: s.cars.map((c) => (c.id === carId ? { ...c, status: 'rented' } : c)),
            bookings: s.bookings.map((b) => (b.id === id ? { ...b, status: 'active', pickup: { km: car.km, fuel: 8, damages: [DMG.oldScratch] } } : b)),
          }
        })
      },
      // Renter: 8 return photos + readings (status stays active)
      submitReturn: (id, km, fuel) => patch(id, (b) => ({ ...b, returnSubmitted: { km, fuel, at: new Date().toISOString() } })),

      // Office: "استلمت السيارة" -> returned, report built from the camera's comparison
      receive: (id) => {
        setState((s) => {
          const carId = carOfBooking(s, id)
          return {
            ...s,
            cars: s.cars.map((c) => (c.id === carId ? { ...c, status: 'awaiting_review' } : c)),
            bookings: s.bookings.map((b) => {
              if (b.id !== id) return b
              const km = b.returnSubmitted?.km ?? (b.pickup?.km ?? 0) + 640
              const fuel = b.returnSubmitted?.fuel ?? 6
              return {
                ...b, status: 'returned',
                ret: { km, fuel, receivedAt: new Date().toISOString() },
                report: { status: 'awaiting_office_review', damages: [{ ...DMG.dent, state: 'new' }, { ...DMG.oldScratch, state: 'pre_existing' }, { ...DMG.lowConf, state: 'needs_confirmation' }] },
              }
            }),
          }
        })
        toast('تم الاستلام. التقرير جاهز للمراجعة')
      },
      // Office: confirm (with repair cost) or reject a damage
      reviewDamage: (id, dmgId, confirmed, cost) => patch(id, (b) => ({
        ...b,
        report: { ...b.report, damages: b.report.damages.map((d) => (d.id === dmgId ? { ...d, state: confirmed ? 'confirmed' : 'rejected', cost: confirmed ? cost : undefined } : d)) },
      })),
      setCost: (id, dmgId, cost) => patch(id, (b) => ({ ...b, report: { ...b.report, damages: b.report.damages.map((d) => (d.id === dmgId ? { ...d, cost } : d)) } })),
      // Office: approve -> awaiting_renter (or closed when the total is 0); car -> available | maintenance
      approve: (id, total, carStatus) => {
        setState((s) => {
          const carId = carOfBooking(s, id)
          return {
            ...s,
            cars: s.cars.map((c) => (c.id === carId ? { ...c, status: carStatus } : c)),
            bookings: s.bookings.map((b) => (b.id === id
              ? { ...b, status: total === 0 ? 'closed' : b.status, report: { ...b.report, status: total === 0 ? 'closed' : 'awaiting_renter', approvedAt: new Date().toISOString() } }
              : b)),
          }
        })
        toast(total === 0 ? 'تم الاعتماد. ما فيه مبالغ، وتقفل العقد' : 'تم الاعتماد، وانرسل التقرير للعميل')
      },
      // Renter: pay the report -> closed (Tajeer contract closed, mocked)
      payReport: (id, total) => patch(id, (b) => ({ ...b, status: 'closed', total: (b.total ?? 0) + total, report: { ...b.report, status: 'closed', paidAt: new Date().toISOString() } })),
      dispute: (id, reason) => patch(id, (b) => ({ ...b, report: { ...b.report, status: 'disputed', reason } })),

      // Office fleet
      addCar: (car) => { setState((s) => ({ ...s, cars: [...s.cars, { ...car, id: `CAR-${s.seq}`, km: 0 }], seq: s.seq + 1 })); toast('انضافت السيارة للأسطول') },
      setCarStatus: (carId, status) => carPatch(carId, (c) => ({ ...c, status })),
      setPrice: (carId, price) => carPatch(carId, (c) => ({ ...c, price })),
      toast,
    }
  }, [toast])

  const value = useMemo(() => ({ ...state, ...actions }), [state, actions])
  return (
    <Ctx.Provider value={value}>
      {children}
      <div className="aj-toasts" role="status" aria-live="polite">
        {toasts.map((t) => <div key={t.id} className="aj-toast">{t.text}</div>)}
      </div>
    </Ctx.Provider>
  )
}

export const useDemo = () => useContext(Ctx)
