// Member 4 — Ask AJEER as a floating tool on every page (renter and office). It knows the page it is on.
import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { useDemo } from '../demo/store.jsx'
import { Icon } from '../ui/index.js'
import ChatPanel from './ChatPanel.jsx'
import { chatContext } from './context.js'

export default function AgentDock() {
  const { pathname } = useLocation()
  const state = useDemo()
  const [open, setOpen] = useState(false)
  const ctx = chatContext(pathname, state)
  const key = `${ctx.mode}-${ctx.carId ?? ctx.rentalId ?? ''}`

  useEffect(() => {
    if (!open) return undefined
    const k = (e) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('keydown', k)
    return () => document.removeEventListener('keydown', k)
  }, [open])

  if (pathname === '/ask' || pathname.startsWith('/chat/')) return null
  return (
    <>
      {open && (
        <section className="aj-dock" role="dialog" aria-label={ctx.title}>
          <header className="aj-dock-h">
            <span className="aj-dock-av">{Icon.spark}</span>
            <div><b>{ctx.title}</b><span className="aj-muted aj-small">نص أو صوت · يرد من شروط المكتب</span></div>
            <button type="button" className="aj-icon-btn" aria-label="إغلاق" onClick={() => setOpen(false)}>{Icon.close}</button>
          </header>
          <ChatPanel key={key} ctx={ctx} onNavigate={() => setOpen(false)} />
        </section>
      )}
      <button type="button" className={`aj-fab ${open ? 'open' : ''} ${pathname.startsWith('/office') ? 'office' : ''}`} aria-expanded={open} aria-label={open ? 'إغلاق المساعد' : 'اسأل أجير'} onClick={() => setOpen(!open)}>
        {open ? Icon.close : <>{Icon.spark}<span>اسأل أجير</span></>}
      </button>
    </>
  )
}
