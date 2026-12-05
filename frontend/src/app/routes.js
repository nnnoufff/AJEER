// Member 4 — route paths used by the shell, the home page and the pages.
// /reference/* are design references for other members' pages until their real pages exist.
export const DEMO_RENTAL = 'R-2026-0412'
export const DEMO_CAR = 'CAR-0102'
export const COMPANY_ID = 'CO-01' // the demo office (marketplace: CO-01, CO-02, CO-03)

export const ROUTES = {
  home: '/',
  ask: '/ask', // marketplace: search by budget and dates, general questions (text or voice)
  askRental: (id = DEMO_RENTAL) => `/chat/${id}`, // during a rental: answers from the rental's contract
  search: '/search', // Member 3: search and compare offices
  car: (id = DEMO_CAR) => `/cars/${id}`, // Member 3: car details and book
  checkout: (id = DEMO_CAR) => `/checkout/${id}`, // Member 4: booking summary and payment
  myBookings: '/my/bookings', // Member 4
  login: '/login',
  signup: '/signup',
  office: '/office', // Member 4: office dashboard
  officeFleet: '/office/fleet',
  officeBookings: '/office/bookings',
  officeReview: (id = DEMO_RENTAL) => `/office/review/${id}`, // Member 4: damage review (shows Member 1's results)
  pickup: (id = DEMO_RENTAL) => `/pickup/${id}`, // Member 1
  return: (id = DEMO_RENTAL) => `/return/${id}`, // Member 1
  report: (id = DEMO_RENTAL) => `/report/${id}`, // Member 3: return report
  policyUpload: '/policy/upload', // Member 2
  policy: (id = COMPANY_ID) => `/policy/${id}`, // Member 2
  refCars: '/reference/cars',
  refInspection: '/reference/inspection',
  refReport: '/reference/report',
}
