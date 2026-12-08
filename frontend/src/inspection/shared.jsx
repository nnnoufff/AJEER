// Member 1 — pieces shared by the pickup and return pages.
import { useCallback, useEffect, useRef, useState } from 'react'
import FlowHead from '../app/FlowHead.jsx'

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

// The rental's header (UI edit by Member 4): app/FlowHead.jsx, shared with the report page.
export function RentalHead({ rental, title, lead, children }) {
  return <FlowHead rental={rental} title={title} lead={lead}>{children}</FlowHead>
}
