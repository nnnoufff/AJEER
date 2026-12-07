// Member 4 — the signed-in office's cars and bookings.
// Demo mode (VITE_DEMO, default): the demo store. API mode: the gateway (officeApi.js), same shape for the pages.
import { useDemo } from '../../demo/store.jsx'
import { days, officeOf } from '../../demo/logic.js'
import { config } from '../../api/config.js'
import { useOfficeApi } from './officeApi.js'

export const rentOf = (b, car) => car.price * days(b.start, b.end)

export function useOffice() {
  const d = useDemo()
  const officeId = d.session?.office ?? 'CO-01'
  // An office that signed up through the gateway is not in the demo data: its name and city come from the session.
  const office = officeOf(officeId) ?? { id: officeId, name: d.session?.officeName ?? 'مكتبي', city: d.session?.city ?? '', area: '' }
  // The hook order never changes: config.demo is fixed for the whole build.
  if (!config.demo) {
    const api = useOfficeApi(d.session?.role === 'office' ? officeId : null, d.toast) // eslint-disable-line react-hooks/rules-of-hooks
    return { ...d, ...api, office: { ...office, id: officeId } }
  }
  const cars = d.cars.filter((c) => c.office === officeId)
  const byId = Object.fromEntries(cars.map((c) => [c.id, c]))
  const bookings = d.bookings.filter((b) => byId[b.car]).map((b) => ({ ...b, carObj: byId[b.car], rent: rentOf(b, byId[b.car]) }))
  return { ...d, office, cars, bookings, loading: false, error: null, busy: null }
}

// "استلمت السيارة": in API mode the gateway builds the report first (several seconds), then the review page opens.
export async function receiveAndReview(receive, id, go) {
  try {
    await receive(id)
    go(`/office/review/${id}`)
  } catch {
    // the toast already says what went wrong
  }
}
