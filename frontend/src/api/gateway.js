// Member 4 — matches contracts/ajeer_contracts/gateway.py
import { config, request, postJson } from './config.js'

export const login = (phone, otp) => postJson(`${config.gateway}/auth/login`, { phone, otp })

// Cars available for the dates (availability is computed from bookings).
export const listCars = ({ companyId, startAt, endAt, category }) => {
  const q = new URLSearchParams({ company_id: companyId, start_at: startAt, end_at: endAt })
  if (category) q.set('category', category)
  return request(`${config.gateway}/cars?${q}`)
}

// Rentals: contracted -> active -> returned -> closed
export const createRental = (rental) => postJson(`${config.gateway}/rentals`, rental)
export const getRental = (rentalId) => request(`${config.gateway}/rentals/${rentalId}`)
export const acknowledgePickup = (rentalId) => postJson(`${config.gateway}/rentals/${rentalId}/pickup/acknowledge`, {})
export const completeReturn = (rentalId, trafficAccident = false) =>
  postJson(`${config.gateway}/rentals/${rentalId}/return?traffic_accident=${trafficAccident}`, {})
export const closeRental = (rentalId) => postJson(`${config.gateway}/rentals/${rentalId}/close`, {})

export function uploadPhoto(rentalId, { stage, view, takenAt, lat, lng, deviceId, file }) {
  const form = new FormData()
  form.append('stage', stage)
  form.append('view', view)
  form.append('taken_at', takenAt)
  form.append('lat', lat)
  form.append('lng', lng)
  form.append('device_id', deviceId)
  form.append('photo', file)
  return request(`${config.gateway}/rentals/${rentalId}/photos`, { method: 'POST', body: form })
}

// Claims: awaiting_najm -> awaiting_taqdeer -> awaiting_staff_review -> staff_approved -> closed | disputed
export const getClaim = (rentalId) => request(`${config.gateway}/rentals/${rentalId}/claim`)
export const reviewDamage = (claimId, damageId, confirmed) =>
  postJson(`${config.gateway}/claims/${claimId}/damages/${damageId}/review`, { confirmed })
export const approveClaim = (claimId) => postJson(`${config.gateway}/claims/${claimId}/approve`, {})
export const acceptClaim = (claimId) => postJson(`${config.gateway}/claims/${claimId}/accept`, {})
export const disputeClaim = (claimId) => postJson(`${config.gateway}/claims/${claimId}/dispute`, {})

// Ask AJEER. No rentalId -> answers from the company policy (before booking).
export const chat = ({ companyId, rentalId = null, message, photoUrl = null }) =>
  postJson(`${config.gateway}/chat`, { company_id: companyId, rental_id: rentalId, message, photo_url: photoUrl })
