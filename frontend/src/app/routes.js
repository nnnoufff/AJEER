// Member 4 — route paths used by the shell, the home page and the reference designs.
// /reference/* are design references for other members' pages until their real pages exist.
export const DEMO_RENTAL = 'R-2026-0412'
export const COMPANY_ID = 'CO-01' // the rental company (one company, many branches)

export const ROUTES = {
  home: '/',
  ask: '/ask', // before booking: answers from the company policy (S14)
  askRental: (id = DEMO_RENTAL) => `/chat/${id}`, // during a rental: answers from the rental's contract
  cars: '/reference/cars',
  inspection: '/reference/inspection',
  settlement: '/reference/settlement',
}
