// Member 4 — the signed-in office's cars and bookings (from the demo store).
import { useDemo } from '../../demo/store.jsx'
import { days, officeOf } from '../../demo/logic.js'

export const rentOf = (b, car) => car.price * days(b.start, b.end)

export function useOffice() {
  const d = useDemo()
  const officeId = d.session?.office ?? 'CO-01'
  const cars = d.cars.filter((c) => c.office === officeId)
  const byId = Object.fromEntries(cars.map((c) => [c.id, c]))
  const bookings = d.bookings.filter((b) => byId[b.car]).map((b) => ({ ...b, carObj: byId[b.car], rent: rentOf(b, byId[b.car]) }))
  // An office that signed up through the gateway is not in the demo data: its name and city come from the session.
  const office = officeOf(officeId) ?? { id: officeId, name: d.session?.officeName ?? 'مكتبي', city: d.session?.city ?? '', area: '' }
  return { ...d, office, cars, bookings }
}
