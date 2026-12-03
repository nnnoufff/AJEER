// App shell — Member 4.
import { NavLink, Outlet } from 'react-router-dom'
import { useSession } from './session.jsx'
import './layout.css'

const DEMO = 'R-2026-0412'

const STAFF_NAV = [
  { to: '/dashboard', label: 'لوحة الفرع' },
  { to: '/bookings', label: 'الحجوزات' },
  { to: `/pickup/${DEMO}`, label: 'الاستلام' },
  { to: `/return/${DEMO}`, label: 'الإرجاع' },
  { to: `/settlement/${DEMO}`, label: 'المخالصة' },
  { to: '/policy/OFF-07', label: 'سياسة المكتب' },
]

const RENTER_NAV = [
  { to: `/chat/${DEMO}`, label: 'اسأل أجير' },
  { to: `/settlement/${DEMO}`, label: 'مخالصتي' },
]

export default function Layout() {
  const { session, setSession } = useSession()
  const nav = session.role === 'renter' ? RENTER_NAV : STAFF_NAV

  return (
    <div className="shell">
      <header className="topbar">
        <NavLink to="/dashboard" className="brand" aria-label="أجير، الصفحة الرئيسية">
          <BrandMark />
          <span>أجير</span>
        </NavLink>

        <nav className="topnav" aria-label="التنقل الرئيسي">
          {nav.map((item, i) => (
            <NavLink key={item.to + item.label} to={item.to} className="topnav-link">
              <span className="num topnav-idx">{String(i + 1).padStart(2, '0')}</span>
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="role-switch" role="group" aria-label="الدور">
          {[
            ['staff', 'موظف'],
            ['renter', 'مستأجر'],
          ].map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={session.role === value}
              onClick={() => setSession({ ...session, role: value })}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      <main className="page">
        <Outlet />
      </main>
    </div>
  )
}

function BrandMark() {
  return (
    <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden="true">
      <rect x="1" y="1" width="24" height="24" rx="7" fill="var(--ink)" />
      <path d="M7 16.5 L10 9.5 H16 L19 16.5 M8.5 13 H17.5" stroke="var(--bg)" strokeWidth="1.8" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="18.5" cy="7.5" r="2" fill="var(--accent)" />
    </svg>
  )
}
