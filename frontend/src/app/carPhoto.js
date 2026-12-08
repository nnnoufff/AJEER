// Member 4 — the office's cover photo of a car, for pages that only have a rental (my bookings, pickup, return, report).
// One request per office (GET /companies/{id}/cars), cached for the page's life.
import { useEffect, useState } from 'react'
import { companyCars } from '../api/gateway.js'

const cache = new Map()

export function officeCovers(companyId) {
  if (!cache.has(companyId)) {
    cache.set(companyId, companyCars(companyId)
      .then(({ cars }) => Object.fromEntries(cars.map((c) => [c.car_id, c.photo_urls?.[0] ?? null])))
      .catch(() => ({})))
  }
  return cache.get(companyId)
}

export function useCarPhoto(companyId, carId) {
  const [photo, setPhoto] = useState(null)
  useEffect(() => {
    if (!companyId || !carId) return
    let live = true
    officeCovers(companyId).then((m) => live && setPhoto(m[carId] ?? null))
    return () => { live = false }
  }, [companyId, carId])
  return photo
}
