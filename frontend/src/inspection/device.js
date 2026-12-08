// Member 1 — device id and location sent with every inspection photo (PhotoRecord.device_id, lat, lng).
import { useCallback, useEffect, useState } from 'react'
import { config } from '../api/config.js'

// Fixture location (contracts/fixtures/gateway/photo.json), used only in mock mode when the browser gives none.
const MOCK_LOCATION = { lat: 24.7136, lng: 46.6753 }

let sessionId = null
export function getDeviceId() {
  try {
    let id = localStorage.getItem('ajeer.device_id')
    if (!id) {
      id = `WEB-${crypto.randomUUID().slice(0, 8)}`
      localStorage.setItem('ajeer.device_id', id)
    }
    return id
  } catch {
    sessionId ??= `WEB-${Math.random().toString(36).slice(2, 10)}`
    return sessionId
  }
}

// state: 'asking' | 'ok' | 'denied' | 'mock'. The location is optional: photos are taken without it too.
export function useGeo() {
  const [geo, setGeo] = useState({ state: 'asking', lat: null, lng: null })
  const ask = useCallback(() => {
    setGeo((g) => ({ ...g, state: 'asking' }))
    const fail = () => setGeo(config.mock ? { state: 'mock', ...MOCK_LOCATION } : { state: 'denied', lat: null, lng: null })
    if (!('geolocation' in navigator)) return fail()
    navigator.geolocation.getCurrentPosition(
      (p) => setGeo({ state: 'ok', lat: +p.coords.latitude.toFixed(6), lng: +p.coords.longitude.toFixed(6) }),
      fail,
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    )
  }, [])
  useEffect(() => { ask() }, [ask])
  return [geo, ask]
}
