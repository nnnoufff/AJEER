// Member 1 — top-down car with the 8 camera positions and damage dots (uses the shared CarOutline).
import { BLUEPRINT_VIEWS, CarOutline } from '../ui/index.js'
import { VIEW_LABEL } from './labels.js'

const CENTER = { x: 400, y: 270 }

// Puts damage dots on the car body, between the camera position and the centre, spread a little.
function dotPos(view, i) {
  const v = BLUEPRINT_VIEWS.find((p) => p.id === view) ?? CENTER
  const t = 0.42 + 0.08 * (i % 3)
  const off = (i % 2 ? 1 : -1) * 18 * Math.ceil(i / 2)
  const dx = CENTER.x - v.x
  const dy = CENTER.y - v.y
  const len = Math.hypot(dx, dy) || 1
  return { x: v.x + dx * t + (-dy / len) * off, y: v.y + dy * t + (dx / len) * off }
}

// views: { [view]: 'done' | 'current' | 'error' | undefined }
// dots: [{ id, view, tone: 'bad' | 'warn' | 'old' }]
export default function Blueprint({ views = {}, current, onView, dots = [], selected, onDot, label = 'مخطط السيارة من الأعلى' }) {
  const perView = {}
  return (
    <svg viewBox="0 0 800 540" className="ins-bp" role="group" aria-label={label}>
      <CarOutline />
      <text x="64" y="520" className="ins-bp-axis">الأمام</text>
      <text x="736" y="520" className="ins-bp-axis" textAnchor="end">الخلف</text>
      {BLUEPRINT_VIEWS.map((p) => (
        <g
          key={p.id}
          className={`ins-bp-view ${views[p.id] ?? ''} ${current === p.id ? 'current' : ''}`}
          transform={`translate(${p.x} ${p.y})`}
          onClick={onView ? () => onView(p.id) : undefined}
          role={onView ? 'button' : undefined}
          tabIndex={onView ? 0 : undefined}
          aria-label={onView ? `زاوية ${VIEW_LABEL[p.id]}` : undefined}
          onKeyDown={onView ? (e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onView(p.id)) : undefined}
        >
          <circle r="24" className="ins-bp-hit" />
          {current === p.id && <circle r="20" className="ins-bp-ring" />}
          <circle r="9" className="ins-bp-dot" />
        </g>
      ))}
      {dots.map((d) => {
        const i = (perView[d.view] = (perView[d.view] ?? -1) + 1)
        const { x, y } = dotPos(d.view, i)
        return (
          <g key={d.id} className={`ins-bp-dmg ${d.tone} ${selected === d.id ? 'on' : ''}`} onClick={onDot ? () => onDot(d.id) : undefined}>
            {d.tone === 'bad' && <circle cx={x} cy={y} r="22" className="bp-pulse" />}
            <circle cx={x} cy={y} r={selected === d.id ? 13 : 10} className="ins-bp-dmg-dot" />
          </g>
        )
      })}
    </svg>
  )
}
