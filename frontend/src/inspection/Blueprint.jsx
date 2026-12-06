// Member 1 — top-down car diagram with the 8 views and the damages found by the camera.
import { BLUEPRINT_VIEWS, CarOutline } from '../ui/index.js'
import './inspection.css'

const TONE = { new: 'new', confirmed: 'new', needs_confirmation: 'warn' }

// view: highlighted view id; damages: [{ id, x, y, state }]; selected: damage id
export default function Blueprint({ view, damages = [], selected, onPick, label = 'مخطط السيارة من الأعلى' }) {
  return (
    <svg viewBox="0 0 800 540" className="aj-bp" role="img" aria-label={label}>
      <CarOutline />
      <text x="64" y="520" className="bp-axis">الأمام</text>
      <text x="736" y="520" className="bp-axis" textAnchor="end">الخلف</text>
      {BLUEPRINT_VIEWS.map((p) => (
        <g key={p.id} className={`bp-view ${view === p.id ? 'on' : ''}`} transform={`translate(${p.x} ${p.y})`}>
          {view === p.id && <circle r="26" className="bp-target" />}
          <circle r="8" className="bp-view-dot" />
        </g>
      ))}
      {damages.map((d) => (
        <g key={d.id} className={`bp-dmg ${selected === d.id ? 'on' : ''}`} onClick={onPick ? () => onPick(d.id) : undefined}>
          {TONE[d.state] === 'new' && <circle cx={d.x} cy={d.y} r="22" className="bp-pulse" />}
          <circle cx={d.x} cy={d.y} r="10" className={`bp-dmg-dot ${TONE[d.state] ?? ''}`} />
        </g>
      ))}
    </svg>
  )
}
