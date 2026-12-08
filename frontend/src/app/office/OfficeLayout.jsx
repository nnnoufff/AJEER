// Member 4 — office portal shell: sidebar on desktop, top bar + bottom tabs on phones.
import { Link, NavLink, Navigate, Outlet, useLocation } from 'react-router-dom'
import { Icon, Logo } from '../../ui/index.js'
import { useOffice } from './useOffice.js'
import './office.css'

export default function OfficeLayout({ dock }) {
  const { session, office, bookings, logout, loading, error, reload } = useOffice()
  const { pathname } = useLocation()
  if (session?.role !== 'office') return <Navigate to="/login?role=office" replace />

  const requests = bookings.filter((b) => b.status === 'requested').length
  const review = bookings.filter((b) => b.report?.status === 'awaiting_office_review').length
  const links = [
    { to: '/office', label: 'الرئيسية', icon: Icon.home, end: true },
    { to: '/office/bookings', label: 'الحجوزات', icon: Icon.list, badge: requests + review },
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
        <div className="aj-side-office">
          <span className="aj-side-av">{office.name.replace('مكتب ', '').slice(0, 1)}</span>
          <div><b>{office.name}</b><span className="aj-muted aj-small">{office.city} · {office.area}</span></div>
        </div>
        <nav aria-label="أقسام المكتب">{nav('aj-side-link')}</nav>
        <div className="aj-side-foot">
          <Link to="/" className="aj-side-link">{Icon.swap}<span>واجهة العميل</span></Link>
          <button type="button" className="aj-side-link" onClick={logout}>{Icon.logout}<span>خروج ({session.name})</span></button>
        </div>
      </aside>

      <header className="aj-otop">
        <Logo to="/office" size="sm" />
        <span className="aj-otop-name">{office.name}</span>
        <button type="button" className="aj-icon-btn" aria-label="خروج" onClick={logout}>{Icon.logout}</button>
      </header>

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
      <nav className="aj-otabs" aria-label="أقسام المكتب">{nav('')}</nav>
      {dock}
    </div>
  )
}
