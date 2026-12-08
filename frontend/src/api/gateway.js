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
export const addCar = (companyId, car) => postJson(`${g}/companies/${companyId}/cars`, car)
export const setCarStatus = (carId, status) => postJson(`${g}/cars/${carId}/status`, { status })

// Marketplace search across offices (ranking and budget: decision service, Member 3).
export const searchCars = ({ startAt, endAt, city, category, maxDailyRate }) => {
  const q = new URLSearchParams({ start_at: startAt, end_at: endAt })
  if (city) q.set('city', city)
  if (category) q.set('category', category)
  if (maxDailyRate) q.set('max_daily_rate_sar', maxDailyRate)
  return request(`${g}/cars/search?${q}`)
}

// Rentals: requested -> contracted (office accepts, Tajeer) | rejected -> active -> returned -> closed
export const createRental = ({ carId, startAt, endAt }) => postJson(`${g}/rentals`, { car_id: carId, start_at: startAt, end_at: endAt })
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
export const acceptRental = (rentalId) => postJson(`${g}/rentals/${rentalId}/accept`, {})
export const rejectRental = (rentalId) => postJson(`${g}/rentals/${rentalId}/reject`, {})
export const acknowledgePickup = (rentalId) => postJson(`${g}/rentals/${rentalId}/pickup/acknowledge`, {})

// Photos: pickup and return use the same 8 guided views.
export function uploadPhoto(rentalId, { stage, view, takenAt, lat, lng, deviceId, file }) {
  const form = new FormData()
  form.append('stage', stage)
  form.append('view', view)
  form.append('taken_at', takenAt)
  form.append('lat', lat)
  form.append('lng', lng)
  form.append('device_id', deviceId)
  form.append('photo', file)
  return request(`${g}/rentals/${rentalId}/photos`, { method: 'POST', body: form })
}

// Return: renter submits readings after the 8 photos; the office receives the car (builds the report).
export const submitReturn = (rentalId, { odometerKm, fuelEighths }) =>
  postJson(`${g}/rentals/${rentalId}/return`, { odometer_km: odometerKm, fuel_eighths: fuelEighths })
export const receiveCar = (rentalId) => postJson(`${g}/rentals/${rentalId}/receive`, {})

// Return report: awaiting_office_review -> awaiting_renter -> closed (paid) | disputed
export const getReport = (rentalId) => request(`${g}/rentals/${rentalId}/report`)
export const reviewDamage = (reportId, damageId, { confirmed, repairCost = null }) =>
  postJson(`${g}/reports/${reportId}/damages/${damageId}/review`, { confirmed, repair_cost_sar: repairCost })
export const approveReport = (reportId) => postJson(`${g}/reports/${reportId}/approve`, {})
export const disputeReport = (reportId, reason) => postJson(`${g}/reports/${reportId}/dispute`, { reason })

// Payments (mocked provider). purpose: 'booking' | 'return_report'
export const pay = (rentalId, purpose) => postJson(`${g}/payments`, { rental_id: rentalId, purpose })
export const refund = (paymentId) => postJson(`${g}/payments/${paymentId}/refund`, {})

// Ask AJEER (text or voice; voice is turned into text in the browser).
// No company and no rental -> marketplace search. The answer may carry offers and a booking draft:
// the agent never books, the renter presses confirm (createRental, then pay).
export const chat = ({ companyId = null, rentalId = null, message, photoUrl = null }) =>
  postJson(`${g}/chat`, { company_id: companyId, rental_id: rentalId, message, photo_url: photoUrl })
