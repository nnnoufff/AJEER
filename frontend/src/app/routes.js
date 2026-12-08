// Member 4 — route paths used by the shell, the home page and the pages.
export const DEMO_RENTAL = 'R-0412' // active rental of the demo renter's office
export const DEMO_CAR = 'CAR-01'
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
  officeLogin: '/login?role=office',
  signup: '/signup',
  office: '/office', // Member 4: office dashboard
  officeFleet: '/office/fleet',
  officeMaintenance: '/office/maintenance',
  officeBookings: '/office/bookings',
  officePolicy: '/office/policy', // Member 2: the office's terms and policy upload
  officeReview: (id = 'R-0405') => `/office/review/${id}`, // Member 4: damage review (shows Member 1's results)
  pickup: (id = 'R-0431') => `/pickup/${id}`, // Member 1
  return: (id = DEMO_RENTAL) => `/return/${id}`, // Member 1
  report: (id = 'R-0377') => `/report/${id}`, // Member 3: return report
  policy: (id = COMPANY_ID) => `/policy/${id}`, // Member 2: an office's public terms
  reset: '/reset', // demo: back to the seed data
}
