// Member 1 — matches contracts/ajeer_contracts/vision.py
import { config, request, postJson } from './config.js'

export function inspect(rentalId, view, file) {
  const form = new FormData()
  form.append('rental_id', rentalId)
  form.append('view', view)
  form.append('photo', file)
  return request(`${config.vision}/inspect`, { method: 'POST', body: form })
}

export const compare = (rentalId, pickupPhotos, returnPhotos) =>
  postJson(`${config.vision}/compare`, { rental_id: rentalId, pickup_photos: pickupPhotos, return_photos: returnPhotos })
