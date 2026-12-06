// Member 4 — shared building blocks for every page (Airbnb / Stripe-style: calm, few words, clear status).
import { useEffect } from 'react'
import { Icon } from './Icon.jsx'

// tone: '' | ok | warn | bad | info
export const Pill = ({ tone = '', children }) => <span className={`aj-pill ${tone}`}>{children}</span>

export function Stat({ label, value, hint, tone, icon }) {
  return (
    <div className={`aj-stat ${tone ?? ''}`}>
      <div className="aj-stat-top"><span>{label}</span>{icon && <span className="aj-stat-i">{icon}</span>}</div>
      <p className="aj-stat-v">{value}</p>
      {hint && <p className="aj-stat-h">{hint}</p>}
    </div>
  )
}

export function Modal({ title, onClose, children, wide }) {
  useEffect(() => {
    const k = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', k)
    document.body.style.overflow = 'hidden'
    return () => { document.removeEventListener('keydown', k); document.body.style.overflow = '' }
  }, [onClose])
  return (
    <div className="aj-modal-bg" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`aj-modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="aj-modal-head">
          <h2 className="aj-h4">{title}</h2>
          <button type="button" className="aj-icon-btn" aria-label="إغلاق" onClick={onClose}>{Icon.close}</button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function Field({ label, children, hint }) {
  return (
    <label className="aj-field">
      <span className="aj-field-l">{label}</span>
      {children}
      {hint && <span className="aj-field-h">{hint}</span>}
    </label>
  )
}

// steps: labels; at: index of the current step
export function Progress({ steps, at, rejected }) {
  return (
    <ol className={`aj-prog ${rejected ? 'rejected' : ''}`} aria-label="مراحل الحجز">
      {steps.map((s, i) => (
        <li key={s} className={i < at ? 'done' : i === at ? 'now' : ''} aria-current={i === at ? 'step' : undefined}>
          <span className="aj-prog-dot">{i < at && Icon.check}</span>
          <span className="aj-prog-l">{s}</span>
        </li>
      ))}
    </ol>
  )
}

export function Empty({ title, text, action }) {
  return (
    <div className="aj-empty-box">
      <p className="aj-h4">{title}</p>
      {text && <p className="aj-muted">{text}</p>}
      {action}
    </div>
  )
}

// Fuel in eighths (0-8), as on the car's gauge.
export function FuelPicker({ value, onChange }) {
  return (
    <div className="aj-fuel" role="radiogroup" aria-label="الوقود">
      {Array.from({ length: 8 }, (_, i) => i + 1).map((n) => (
        <button key={n} type="button" role="radio" aria-checked={value === n} aria-label={`${n} من 8`} className={n <= value ? 'on' : ''} onClick={() => onChange(n)} />
      ))}
      <span className="aj-fuel-v">{value}/8</span>
    </div>
  )
}

export function Rating({ value, trips }) {
  return <span className="aj-rating">{Icon.star} {value}{trips ? <span className="aj-muted"> ({trips.toLocaleString('en-US')})</span> : null}</span>
}
