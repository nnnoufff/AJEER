// Member 1 — pieces shared by the pickup and return pages.
import { useCallback, useEffect, useRef, useState } from 'react'
import { PageHead } from '../ui/index.js'
import { RENTAL_STATUS } from './labels.js'

// Photos taken in this session, per view. setShot(view, patch) merges the patch.
export function useShots() {
  const [shots, setShots] = useState({})
  const urls = useRef(new Set())
  const setShot = useCallback((view, patch) => {
    if (patch.url) urls.current.add(patch.url)
    setShots((s) => ({ ...s, [view]: { ...s[view], ...patch } }))
  }, [])
  useEffect(() => () => urls.current.forEach((u) => URL.revokeObjectURL(u)), [])
  return [shots, setShot]
}

export function RentalHead({ rental, rentalId, title, lead, children }) {
  const car = rental ? `${rental.car_make} ${rental.car_model} ${rental.car_year} • ${rental.plate}` : ''
  return (
    <PageHead eyebrow={`عقد ${rentalId}${car ? ` • ${car}` : ''}`} title={title} lead={lead}>
      {rental && <p className="ins-chip-status">حالة العقد: <strong>{RENTAL_STATUS[rental.status] ?? rental.status}</strong></p>}
      {children}
    </PageHead>
  )
}
