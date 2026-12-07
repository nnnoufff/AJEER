// AJEER animated logo (design from the team, Dec 2026). Import once; scales with `size` (font-size).
// Usage: <AjeerLogo size={40} />  <AjeerLogo size={64} dark />  <AjeerLogo animate={false} />
import './ajeer-logo.css'

export function AjeerLogo({ size = 120, dark = false, animate = true, className = '' }) {
  const cls = ['ajl', dark && 'ajl--dark', !animate && 'ajl--static', className].filter(Boolean).join(' ')
  return (
    <span className={cls} style={{ fontSize: size }} role="img" aria-label="أجير">
      <span className="ajl-body" aria-hidden="true">
        <span className="ajl-word">أحىر</span>
        <span className="ajl-lines"><i></i><i></i><i></i></span>
        <span className="ajl-wheel ajl-w1"></span>
        <span className="ajl-wheel ajl-w2"></span>
        <span className="ajl-wheel ajl-w3"></span>
      </span>
      <span className="ajl-road" aria-hidden="true"></span>
    </span>
  )
}

export default AjeerLogo
