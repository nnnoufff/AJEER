// Member 4 — what Ask AJEER knows about the page the user is on.
import { matchPath } from 'react-router-dom'

export function chatContext(pathname, state) {
  if (pathname.startsWith('/office')) return { mode: 'office', officeId: state.session?.office ?? 'CO-01', title: 'مساعد المكتب' }
  const car = matchPath('/cars/:carId', pathname) || matchPath('/checkout/:carId', pathname)
  if (car) return { mode: 'car', carId: car.params.carId, title: 'اسأل عن السيارة' }
  const r = ['/pickup/:id', '/return/:id', '/report/:id', '/chat/:id'].map((p) => matchPath(p, pathname)).find(Boolean)
  if (r) return { mode: 'rental', rentalId: r.params.id, title: 'اسأل عن عقدك' }
  // A renter on «حجوزاتي» or the general chat with a car in hand: the chat is about that booking (the gateway does the same).
  if (pathname.startsWith('/my') || pathname === '/ask') {
    const active = state.bookings.find((b) => b.renterId === state.session?.id && b.status === 'active')
    if (active) return { mode: 'rental', rentalId: active.id, title: 'اسأل عن عقدك' }
  }
  return { mode: 'market', title: 'اسأل أجير' }
}
