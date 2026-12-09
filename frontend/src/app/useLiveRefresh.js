// Member 4 — keeps a page's data fresh while it is open, so the renter sees the office's decision (and the office sees
// a new request) without reloading. Runs `refresh` every `ms` while the tab is visible, and right away when the user
// comes back to the tab. Never runs two refreshes at once. Off when `enabled` is false (demo mode, no session).
import { useEffect, useRef } from 'react'

export const LIVE_MS = 12000

export function useLiveRefresh(refresh, { ms = LIVE_MS, enabled = true } = {}) {
  const fn = useRef(refresh)
  fn.current = refresh

  useEffect(() => {
    if (!enabled) return undefined
    let running = false
    const tick = async () => {
      if (running || document.visibilityState !== 'visible') return
      running = true
      try { await fn.current() } catch { /* a background refresh keeps the data it has */ } finally { running = false }
    }
    const id = setInterval(tick, ms)
    const onVisible = () => { if (document.visibilityState === 'visible') tick() }
    document.addEventListener('visibilitychange', onVisible)
    window.addEventListener('focus', onVisible)
    return () => {
      clearInterval(id)
      document.removeEventListener('visibilitychange', onVisible)
      window.removeEventListener('focus', onVisible)
    }
  }, [ms, enabled])
}
