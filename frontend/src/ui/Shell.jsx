// Member 4 — page shell pieces: logo, top nav, page head, footer.
import { useEffect, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { Icon } from './Icon.jsx'

export function Logo({ to = '/' }) {
  return (
    <Link to={to} className="aj-logo" aria-label="أجير — الرئيسية">
      <svg viewBox="0 0 28 28" width="26" height="26" aria-hidden="true">
        <rect x="2" y="2" width="24" height="24" rx="8" fill="var(--ink)" />
        <path d="M8 18.5 14 8l6 10.5" fill="none" stroke="var(--accent-on-ink)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span>أجير</span>
    </Link>
  )
}

// links: [{ to, label }]; cta: { to, label }; secondary: { to, label } (hidden on phones).
export function Nav({ links, cta, secondary }) {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  useEffect(() => {
    setOpen(false)
  }, [pathname])

  return (
    <header className="aj-nav">
      <div className="aj-nav-in">
        <Logo />
        <nav className="aj-links" aria-label="الأقسام">
          {links.map((n) => <NavLink key={n.to} to={n.to}>{n.label}</NavLink>)}
        </nav>
        <div className="aj-nav-end">
          {secondary && <Link to={secondary.to} className="aj-btn aj-btn-ghost aj-hide-sm">{secondary.label}</Link>}
          {cta && <Link to={cta.to} className="aj-btn aj-btn-ink">{cta.label}</Link>}
          <button type="button" className="aj-icon-btn aj-show-sm" aria-label={open ? 'إغلاق القائمة' : 'القائمة'} aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? Icon.close : Icon.menu}
          </button>
        </div>
      </div>
      {open && (
        <nav className="aj-sheet" aria-label="القائمة">
          {links.map((n) => <NavLink key={n.to} to={n.to}>{n.label}</NavLink>)}
          {secondary && <Link to={secondary.to}>{secondary.label}</Link>}
        </nav>
      )}
    </header>
  )
}

export function PageHead({ eyebrow, title, lead, children }) {
  return (
    <section className="aj-pagehead aj-wrap">
      {eyebrow && <p className="aj-eyebrow" data-reveal>{eyebrow}</p>}
      <h1 className="aj-h1" data-reveal>{title}</h1>
      {lead && <p className="aj-lead" data-reveal>{lead}</p>}
      {children}
    </section>
  )
}

// columns: [{ title, links: [{ to, label }] }]; note and legal are plain text.
export function Footer({ note, columns, legal }) {
  return (
    <footer className="aj-foot">
      <div className="aj-wrap aj-foot-grid">
        <div>
          <Logo />
          {note && <p className="aj-muted aj-foot-note">{note}</p>}
        </div>
        {columns.map((c) => (
          <div key={c.title}>
            <h2 className="aj-foot-h">{c.title}</h2>
            {c.links.map((l) => <Link key={l.to + l.label} to={l.to}>{l.label}</Link>)}
          </div>
        ))}
      </div>
      <div className="aj-wrap aj-foot-base aj-muted">
        <span>© 2026 أجير</span>
        {legal && <span>{legal}</span>}
      </div>
    </footer>
  )
}
