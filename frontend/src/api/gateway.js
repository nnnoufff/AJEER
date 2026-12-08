// Member 4 — matches contracts/ajeer_contracts/gateway.py
import { config, request, postJson } from './config.js'

const g = config.gateway

// Accounts: role 'renter' | 'office'. Both return { token, role, user_id, name, company_id }.
export const signup = ({ role, name, phone, password, companyName = null, city = null }) =>
  postJson(`${g}/auth/signup`, { role, name, phone, password, company_name: companyName, city })
export const login = (phone, password, role = 'renter') => postJson(`${g}/auth/login`, { phone, password, role })

// Offices and cars
export const listCompanies = () => request(`${g}/companies`)
export const companyCars = (companyId) => request(`${g}/companies/${companyId}/cars`)
// The office's terms (PolicyTerms), read through the gateway: the policy service is internal.
export const companyTerms = (companyId) => request(`${g}/companies/${companyId}/terms`)
// Office: the terms it enters itself (insurance type, deductible, minimum driver age). source: 'office' | 'tga'
export const termsForm = (companyId) => request(`${g}/companies/${companyId}/terms/form`)
export const saveTermsForm = (companyId, { insuranceType, deductible = null, minAge = null }) =>
  request(`${g}/companies/${companyId}/terms/form`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ insurance_type: insuranceType, deductible_sar: deductible, min_driver_age: minAge }),
  })
// Office: upload its policy document; the policy service extracts the terms (UploadPolicyResponse).
export function uploadCompanyPolicy(companyId, file) {
  const form = new FormData()
  form.append('file', file)
  return request(`${g}/companies/${companyId}/policy`, { method: 'POST', body: form })
}
export const addCar = (companyId, car) => postJson(`${g}/companies/${companyId}/cars`, car)
export const setCarStatus = (carId, status) => postJson(`${g}/cars/${carId}/status`, { status })
// Office photos of a car (shown to renters; the first is the cover).
export function addCarPhoto(carId, file) {
  const form = new FormData()
  form.append('photo', file)
  return request(`${g}/cars/${carId}/photos`, { method: 'POST', body: form })
}
export function removeCarPhoto(carId, url) {
  const form = new FormData()
  form.append('url', url)
  return request(`${g}/cars/${carId}/photos/remove`, { method: 'POST', body: form })
}

// Marketplace search across offices (ranking and budget: decision service, Member 3).
export const searchCars = ({ startAt, endAt, city, category, maxDailyRate }) => {
  const q = new URLSearchParams({ start_at: startAt, end_at: endAt })
  if (city) q.set('city', city)
  if (category) q.set('category', category)
  if (maxDailyRate) q.set('max_daily_rate_sar', maxDailyRate)
  return request(`${g}/cars/search?${q}`)
}

// Rentals: requested -> contracted (office accepts, Tajeer) | rejected -> active -> returned -> closed
export const createRental = ({ carId, startAt, endAt, licenceExpiry = null }) =>
  postJson(`${g}/rentals`, { car_id: carId, start_at: startAt, end_at: endAt, licence_expiry: licenceExpiry })
export const getRental = (rentalId) => request(`${g}/rentals/${rentalId}`)
export const myRentals = () => request(`${g}/me/rentals`)
export const companyRentals = (companyId, status) =>
  request(`${g}/companies/${companyId}/rentals${status ? `?status=${status}` : ''}`)
// What an office sees about a renter who booked with it: level + counts over all their completed rentals.
export const renterReputation = (companyId, renterId) => request(`${g}/companies/${companyId}/renters/${renterId}/reputation`)
// Advice for the office: a suggested deposit for a booking request (class base moved by the renter's reputation).
export const depositSuggestion = (companyId, rentalId) => request(`${g}/companies/${companyId}/rentals/${rentalId}/deposit`)
// Predictive maintenance: when each car's oil change falls due, and the booking they would hit.
export const companyMaintenance = (companyId) => request(`${g}/companies/${companyId}/maintenance`)
export const recordService = (carId, item, odometerKm) => postJson(`${g}/cars/${carId}/service`, { item, odometer_km: odometerKm })
export const officeDashboard = (companyId) => request(`${g}/companies/${companyId}/dashboard`)
// This month's payments (bookings, extensions, return reports; refunds not counted): the agent gives the same figure.
export const officeIncome = (companyId) => request(`${g}/companies/${companyId}/income`)
export const acceptRental = (rentalId) => postJson(`${g}/rentals/${rentalId}/accept`, {})
export const rejectRental = (rentalId) => postJson(`${g}/rentals/${rentalId}/reject`, {})
// Renter cancels before the office accepts -> cancelled, booking payment refunded.
export const cancelRental = (rentalId) => postJson(`${g}/rentals/${rentalId}/cancel`, {})
// Office cancels an accepted booking before pickup (refund, Tajeer closed). reason is kept in the audit log.
export const officeCancel = (rentalId, reason) => postJson(`${g}/rentals/${rentalId}/office-cancel`, { reason })

// Extensions (TGA 4801 Art. 34): the renter asks and pays, the office approves (or rejects: refund).
export const requestExtension = (rentalId, days) => postJson(`${g}/rentals/${rentalId}/extensions`, { days })
export const listExtensions = (rentalId) => request(`${g}/rentals/${rentalId}/extensions`)
export const approveExtension = (id) => postJson(`${g}/extensions/${id}/approve`, {})
export const rejectExtension = (id) => postJson(`${g}/extensions/${id}/reject`, {})
export const cancelExtension = (id) => postJson(`${g}/extensions/${id}/cancel`, {})

// The renter's licence expiry, asked once at checkout (TGA 4801 Art. 47).
export const myLicence = () => request(`${g}/me/licence`)
// The renter acknowledges the pickup report with the car's odometer and fuel (both are part of the contract).
export const acknowledgePickup = (rentalId, { odometerKm, fuelEighths }) =>
  postJson(`${g}/rentals/${rentalId}/pickup/acknowledge`, { odometer_km: odometerKm, fuel_eighths: fuelEighths })

// Photos: pickup and return use the same 8 guided views.
export function uploadPhoto(rentalId, { stage, view, takenAt, lat, lng, deviceId, file }) {
  const form = new FormData()
  form.append('stage', stage)
  form.append('view', view)
  form.append('taken_at', takenAt)
  if (lat != null && lng != null) { // the location is optional
    form.append('lat', lat)
    form.append('lng', lng)
  }
  form.append('device_id', deviceId)
  form.append('photo', file)
  return request(`${g}/rentals/${rentalId}/photos`, { method: 'POST', body: form })
}

// Damage check of a stored photo (the gateway sends the locked photo to vision; the page never calls vision itself).
export const inspectPhoto = (rentalId, stage, view) => postJson(`${g}/rentals/${rentalId}/photos/${stage}/${view}/inspect`, {})

// Return: renter submits readings after the 8 photos; the office receives the car (builds the report).
export const submitReturn = (rentalId, { odometerKm, fuelEighths }) =>
  postJson(`${g}/rentals/${rentalId}/return`, { odometer_km: odometerKm, fuel_eighths: fuelEighths })
export const receiveCar = (rentalId) => postJson(`${g}/rentals/${rentalId}/receive`, {})

// Return report: awaiting_office_review -> awaiting_renter -> closed (paid) | disputed
export const getReport = (rentalId) => request(`${g}/rentals/${rentalId}/report`)
export const reviewDamage = (reportId, damageId, { confirmed, repairCost = null }) =>
  postJson(`${g}/reports/${reportId}/damages/${damageId}/review`, { confirmed, repair_cost_sar: repairCost })
export const approveReport = (reportId) => postJson(`${g}/reports/${reportId}/approve`, {})
// The office answers a dispute with the agreed amount (0 drops the claim).
export const resolveDispute = (reportId, amountSar) => postJson(`${g}/reports/${reportId}/resolve`, { amount_sar: amountSar })
export const disputeReport = (reportId, reason) => postJson(`${g}/reports/${reportId}/dispute`, { reason })

// Payments (mocked provider). purpose: 'booking' | 'return_report'
export const pay = (rentalId, purpose) => postJson(`${g}/payments`, { rental_id: rentalId, purpose })
export const refund = (paymentId) => postJson(`${g}/payments/${paymentId}/refund`, {})

// Ask AJEER (text or voice; voice is turned into text in the browser).
// No company and no rental -> marketplace search. The answer may carry offers and a booking draft:
// the agent never books, the renter presses confirm (createRental, then pay).
export const chat = ({ companyId = null, rentalId = null, message, photoUrl = null }) =>
  postJson(`${g}/chat`, { company_id: companyId, rental_id: rentalId, message, photo_url: photoUrl })
