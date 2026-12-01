// Member 4 — matches contracts/ajeer_contracts/gateway.py
import { config, request, postJson } from './config.js'

export const login = (phone, otp) => postJson(`${config.gateway}/auth/login`, { phone, otp })
export const getRental = (rentalId) => request(`${config.gateway}/rentals/${rentalId}`)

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

export const chat = (rentalId, message, photoUrl = null) =>
  postJson(`${config.gateway}/chat`, { rental_id: rentalId, message, photo_url: photoUrl })
