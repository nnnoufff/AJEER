// Shared UI components — Member 4. Every page builds on these.
import { FileText } from 'lucide-react'

export function Button({ variant = 'primary', size, as: Tag = 'button', className = '', ...props }) {
  const cls = ['btn', `btn-${variant}`, size === 'sm' && 'btn-sm', className].filter(Boolean).join(' ')
  return <Tag className={cls} {...(Tag === 'button' ? { type: 'button' } : {})} {...props} />
}

export function Card({ night = false, className = '', ...props }) {
  return <section className={['card', night && 'card-night', className].filter(Boolean).join(' ')} {...props} />
}

const BADGE_TONES = { neutral: '', accent: 'badge-accent', ok: 'badge-ok', warn: 'badge-warn' }

export function Badge({ tone = 'neutral', dot = false, children }) {
  return <span className={['badge', BADGE_TONES[tone], dot && 'badge-dot'].filter(Boolean).join(' ')}>{children}</span>
}

const sar = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })

/** Money in SAR. Pass `max` for a range. `estimate` adds the "تقديري" badge. */
export function Money({ value, max, estimate = false, className = '' }) {
  const text = max != null && max !== value ? `${sar.format(value)} – ${sar.format(max)}` : sar.format(value)
  return (
    <span className={className} style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
      <span className="num">{text}</span> ر.س
      {estimate && <Badge tone="warn">تقديري</Badge>}
    </span>
  )
}

export function ClauseChip({ clause }) {
  if (!clause) return null
  return (
    <span className="clause" title={clause.text}>
      <FileText size={13} aria-hidden="true" /> المصدر: {clause.ref}
    </span>
  )
}

/** Section label like "01 | الإرجاع" from the reference designs. */
export function Eyebrow({ index, children }) {
  return (
    <span className="eyebrow">
      {index && <span className="idx num">{index}</span>}
      {index && <span aria-hidden="true">|</span>}
      {children}
    </span>
  )
}

export function PageHeader({ index, eyebrow, title, subtitle, actions }) {
  return (
    <header className="rise" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', justifyContent: 'space-between', gap: 16, marginBottom: 28 }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0 }}>
        {eyebrow && <Eyebrow index={index}>{eyebrow}</Eyebrow>}
        <h1 style={{ fontSize: 'clamp(28px, 4vw, 40px)', fontWeight: 600, lineHeight: 1.15 }}>{title}</h1>
        {subtitle && <p className="muted" style={{ margin: 0 }}>{subtitle}</p>}
      </div>
      {actions && <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>{actions}</div>}
    </header>
  )
}

export function Stat({ label, value, note, tone }) {
  return (
    <Card style={{ display: 'flex', flexDirection: 'column', gap: 6, padding: 18 }}>
      <span className="muted" style={{ fontSize: 13 }}>{label}</span>
      <span className="num" style={{ fontFamily: 'var(--font-display)', fontSize: 32, fontWeight: 600, lineHeight: 1.1, color: tone === 'accent' ? 'var(--accent)' : 'var(--ink)', textAlign: 'start' }}>
        {value}
      </span>
      {note && <span className="muted" style={{ fontSize: 12 }}>{note}</span>}
    </Card>
  )
}
