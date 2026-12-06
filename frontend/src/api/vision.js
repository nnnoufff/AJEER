// Member 1 — matches contracts/ajeer_contracts/vision.py
import { config, request, postJson } from './config.js'

// POST /inspect — one photo, returns InspectResponse (damages with is_new = null).
export function inspect(rentalId, view, file) {
  const form = new FormData()
  form.append('rental_id', rentalId)
  form.append('view', view)
  form.append('photo', file)
  return request(`${config.vision}/inspect`, { method: 'POST', body: form })
}

// POST /compare — gateway only in the real flow (POST /rentals/{id}/return calls it). Kept for tools and tests.
export const compare = (rentalId, pickupPhotos, returnPhotos) =>
  postJson(`${config.vision}/compare`, { rental_id: rentalId, pickup_photos: pickupPhotos, return_photos: returnPhotos })

// Photos are stored under /data/photos/... (PhotoRecord.url, Damage.photo_before/after).
// The browser needs an HTTP URL for them: VITE_PHOTO_BASE + path (default: the gateway).
// In mock mode there is no photo server, so this returns null and the page shows a placeholder.
const PHOTO_BASE = import.meta.env.VITE_PHOTO_BASE ?? config.gateway
export function photoSrc(path) {
  if (!path) return null
  if (/^(https?:|blob:|data:)/.test(path)) return path
  if (config.mock) return null
  return `${PHOTO_BASE}${path.startsWith('/') ? '' : '/'}${path}`
}
