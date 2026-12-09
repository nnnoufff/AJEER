// The odometer and the fuel are the office's job to record (not built yet). Until then nobody types them: the pickup
// reading is 0 and the return reading is the default daily use x the rental days (offices allow more, so the extra-km
// fee never fires); the tank is full both times, so there is no fuel fee.
export const DEFAULT_DAILY_KM = 200
export const PICKUP_KM = 0
export const FULL_TANK = 8
export const returnKm = (rental) => {
  const days = Math.max(1, Math.ceil((new Date(rental.end_at) - new Date(rental.start_at)) / 86400000))
  return (rental.pickup_odometer_km ?? PICKUP_KM) + DEFAULT_DAILY_KM * days
}
