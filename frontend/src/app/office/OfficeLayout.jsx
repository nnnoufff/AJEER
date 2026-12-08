// Member 4 — office portal shell: sidebar and a top bar on desktop, top bar + bottom tabs on phones.
import { useState } from 'react'
import { Link, NavLink, Navigate, Outlet, useLocation } from 'react-router-dom'
import { Icon, Logo } from '../../ui/index.js'
import { useOffice } from './useOffice.js'
import './office.css'

const building = (
  <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
    <path d="M4 21V5a1 1 0 0 1 1-1h9a1 1 0 0 1 1 1v16M15 10h4a1 1 0 0 1 1 1v10M3 21h18M8 8h3M8 12h3M8 16h3" />
  </svg>
)
const bell = (
  <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
    <path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15L6 16Zm4 4h4" />
  </svg>
)

export default function OfficeLayout({ dock }) {
  const { session, office, bookings, extensions = [], logout, loading, error, reload } = useOffice()
  const { pathname } = useLocation()
  const [menu, setMenu] = useState(false)
  if (session?.role !== 'office') return <Navigate to="/login?role=office" replace />

  const requests = bookings.filter((b) => b.status === 'requested').length
  const review = bookings.filter((b) => b.report?.status === 'awaiting_office_review').length
  const waiting = requests + review + extensions.length
  const hour = new Date().getHours()
  const links = [
    { to: '/office', label: 'الرئيسية', icon: Icon.home, end: true },
    { to: '/office/bookings', label: 'الحجوزات', icon: Icon.calendar, badge: requests + review },
    { to: '/office/fleet', label: 'الأسطول', icon: Icon.car },
    { to: '/office/maintenance', label: 'الصيانة', icon: Icon.gauge },
    { to: '/office/policy', label: 'الشروط', icon: Icon.doc },
  ]
  const nav = (cls) => links.map((l) => (
    <NavLink key={l.to} to={l.to} end={l.end} className={cls}>
      {l.icon}<span>{l.label}</span>{l.badge > 0 && <b className="aj-badge">{l.badge}</b>}
    </NavLink>
  ))

  return (
    <div className="aj-office">
      <aside className="aj-side">
        <Logo to="/office" />
        <nav aria-label="أقسام المكتب">{nav('aj-side-link')}</nav>
        <div className="aj-side-foot">
          <Link to="/" className="aj-side-link">{Icon.swap}<span>واجهة العميل</span></Link>
        </div>
      </aside>

      <header className="aj-otop">
        <Logo to="/office" size="sm" />
        <span className="aj-otop-name">{office.name}</span>
        <button type="button" className="aj-icon-btn" aria-label="خروج" onClick={logout}>{Icon.logout}</button>
      </header>

      <div className="aj-office-col">
        <div className="aj-obar">
          <span className="aj-obar-office">{building}<b>{office.name}</b></span>
          <Link to="/office/bookings" className="aj-obar-bell" aria-label={waiting ? `${waiting} بانتظارك` : 'ما فيه شي بانتظارك'}>
            {bell}{waiting > 0 && <i aria-hidden="true" />}
          </Link>
          <div className="aj-obar-user">
            <button type="button" className="aj-obar-btn" aria-expanded={menu} aria-haspopup="menu" onClick={() => setMenu(!menu)}>
              {Icon.user}<span>{hour < 12 ? 'صباح الخير' : 'مساء الخير'}، {session.name}</span>{Icon.chevron}
            </button>
            {menu && (
              <div className="aj-obar-menu" role="menu">
                <Link to="/" role="menuitem" onClick={() => setMenu(false)}>{Icon.swap} واجهة العميل</Link>
                <button type="button" role="menuitem" onClick={logout}>{Icon.logout} خروج</button>
              </div>
            )}
          </div>
        </div>

        <main key={pathname} className="aj-office-main aj-main">
          {error ? (
            <div className="aj-card aj-office-msg" role="alert">
              <p>{error.status === 401 ? 'انتهت الجلسة. سجّل دخول مرة ثانية.' : 'تعذّر تحميل بيانات المكتب.'}</p>
              {error.status === 401
                ? <button type="button" className="aj-btn aj-btn-ink" onClick={logout}>تسجيل الدخول</button>
                : <button type="button" className="aj-btn aj-btn-ink" onClick={reload}>حاول مرة ثانية</button>}
            </div>
          ) : loading ? <p className="aj-muted aj-office-msg" role="status">جاري التحميل…</p> : <Outlet />}
        </main>
      </div>
      <nav className="aj-otabs" aria-label="أقسام المكتب">{nav('')}</nav>
      {dock}
    </div>
  )
}
