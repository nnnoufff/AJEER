// Member 4 — page shell pieces: logo, top nav, page head, footer.
import { useEffect, useId, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { Icon } from './Icon.jsx'
import { AjeerLogo } from './AjeerLogo.jsx'

// Logo word size in px (the animated logo scales with font-size).
const LOGO_SIZE = { sm: 26, md: 32, lg: 40 }

// AJEER mark: a road seen ahead — two edges (brown, gold) and the dashed lane between them.
export function LogoMark({ className = 'aj-logo-mark' }) {
  const id = useId()
  return (
    <svg viewBox="0 0 48 40" className={className} aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="0" y1="1" x2="1" y2="0">
          <stop offset="0" stopColor="#b8742f" />
          <stop offset="1" stopColor="#e9b57c" />
        </linearGradient>
      </defs>
      <path d="M1 38h13L31 3h-6Z" fill="#2a1712" />
      <path d="M27 38h13L46 3h-6Z" fill={`url(#${id})`} />
      <path d="M21.8 35 23.5 31M25.2 27 26.9 23M28.6 19 30.2 15.4M31.8 11.6 33.2 8.4" stroke="#c8894a" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  )
}

export function Logo({ to = '/', size = 'md' }) {
  return (
    <Link to={to} className={`aj-logo aj-logo-${size}`} aria-label="أجير — الرئيسية">
      <AjeerLogo size={LOGO_SIZE[size] ?? LOGO_SIZE.md} />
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
          {links.map((n) => (n.plain ? <Link key={n.to} to={n.to}>{n.label}</Link> : <NavLink key={n.to} to={n.to} end={n.end}>{n.label}</NavLink>))}
        </nav>
        <div className="aj-nav-end">
          {secondary && <Link to={secondary.to} className="aj-btn aj-btn-ghost aj-hide-sm">{secondary.label}</Link>}
          {cta && <Link to={cta.to} className="aj-btn aj-btn-ink">{cta.icon}{cta.label}</Link>}
          <button type="button" className="aj-icon-btn aj-show-sm" aria-label={open ? 'إغلاق القائمة' : 'القائمة'} aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? Icon.close : Icon.menu}
          </button>
        </div>
      </div>
      {open && (
        <nav className="aj-sheet" aria-label="القائمة">
          {links.map((n) => (n.plain ? <Link key={n.to} to={n.to}>{n.label}</Link> : <NavLink key={n.to} to={n.to} end={n.end}>{n.label}</NavLink>))}
          {secondary && <Link to={secondary.to}>{secondary.label}</Link>}
        </nav>
      )}
    </header>
  )
}

export function PageHead({ eyebrow, title, lead, children }) {
  return (
    <section className="aj-pagehead aj-wrap">
      {eyebrow && <p className="aj-eyebrow">{eyebrow}</p>}
      <h1 className="aj-h1">{title}</h1>
      {lead && <p className="aj-lead">{lead}</p>}
      {children}
    </section>
  )
}

// columns: [{ title, links: [{ to, label }] }]; note and legal are plain text; credit is a last line (node).
export function Footer({ note, columns, legal, credit }) {
  return (
    <footer className="aj-foot">
      <div className="aj-wrap aj-foot-grid">
        <div>
          <Logo size="lg" />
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
      {credit && <p className="aj-wrap aj-foot-credit aj-muted">{credit}</p>}
    </footer>
  )
}
