// Top-down car blueprint with damage callouts — Member 4 (shared).
// Usage: <CarBlueprint damages={damages} selectedId={id} onSelect={(d) => ...} />
// `damages` follow the Damage contract (contracts/ajeer_contracts/vision.py).
import { useState } from 'react'
import { partLabel, pointFor, SEVERITY_LABELS, TYPE_LABELS } from './carParts.js'
import './carBlueprint.css'

const W = 800
const H = 540
const OY = 30 // car is drawn 30px lower to leave room for callouts above and below
const CALLOUT_TOP = 84 // leader end for right-side damages
const CALLOUT_BOTTOM = 452 // leader end for left-side damages

export default function CarBlueprint({ damages = [], selectedId, onSelect, showOld = true }) {
  const [hoverId, setHoverId] = useState(null)
  const visible = damages.filter((d) => showOld || d.is_new !== false)

  const items = visible.map((d) => {
    const [x, py] = pointFor(d)
    const y = py + OY
    const above = y < H / 2
    return { d, x, y, above, endY: above ? CALLOUT_TOP : CALLOUT_BOTTOM }
  })

  return (
    <div className="bp" role="group" aria-label="مخطط السيارة من الأعلى مع مواقع الأضرار">
      <svg className="bp-svg" viewBox={`0 0 ${W} ${H}`} aria-hidden="true">
        <g transform={`translate(0 ${OY})`}><CarOutline /></g>
        {items.map(({ d, x, y, endY }) => {
          const active = d.damage_id === selectedId || d.damage_id === hoverId
          return (
            <g key={d.damage_id} className={['bp-mark', d.is_new ? 'is-new' : 'is-old', active && 'is-active'].filter(Boolean).join(' ')}>
              <line x1={x} y1={y} x2={x} y2={endY} className="bp-leader" />
              {d.is_new && <circle cx={x} cy={y} r="14" className="bp-pulse" />}
              <circle cx={x} cy={y} r="7" className="bp-dot" />
            </g>
          )
        })}
      </svg>

      {items.map(({ d, x, endY, above }) => {
        const active = d.damage_id === selectedId
        return (
          <button
            key={d.damage_id}
            type="button"
            className={['bp-callout', d.is_new ? 'is-new' : 'is-old', above ? 'above' : 'below', active && 'is-active'].filter(Boolean).join(' ')}
            style={{ left: `${(x / W) * 100}%`, top: `${(endY / H) * 100}%` }}
            onClick={() => onSelect?.(d)}
            onMouseEnter={() => setHoverId(d.damage_id)}
            onMouseLeave={() => setHoverId(null)}
            onFocus={() => setHoverId(d.damage_id)}
            onBlur={() => setHoverId(null)}
            aria-pressed={active}
          >
            <span className="bp-tag">{d.is_new ? 'ضرر جديد' : 'ضرر سابق'}</span>
            <span className="bp-part">{partLabel(d)}</span>
            <span className="bp-meta">
              {TYPE_LABELS[d.type] ?? d.type} · {SEVERITY_LABELS[d.severity] ?? d.severity} · <span className="num">{Math.round(d.confidence * 100)}%</span>
            </span>
          </button>
        )
      })}

      <span className="bp-axis bp-front">الأمام</span>
      <span className="bp-axis bp-rear">الخلف</span>
    </div>
  )
}

function CarOutline() {
  return (
    <g className="bp-car">
      {/* body */}
      <path d="M150,142 C108,148 90,182 88,240 C90,298 108,332 150,338 L640,338 C692,336 714,306 716,240 C714,174 692,144 640,142 Z" />
      {/* hood centre line */}
      <path d="M104,240 L252,240" className="bp-thin" strokeDasharray="4 6" />
      {/* windshield, roof, rear window */}
      <path d="M268,166 L322,176 L322,304 L268,314 C252,280 252,200 268,166 Z" />
      <rect x="322" y="176" width="226" height="128" rx="10" />
      <path d="M548,176 L590,166 C606,200 606,280 590,314 L548,304 Z" />
      {/* door seams */}
      <path d="M322,142 L322,176 M440,142 L440,176 M558,142 L558,170 M322,304 L322,338 M440,304 L440,338 M558,310 L558,338" className="bp-thin" />
      {/* mirrors */}
      <ellipse cx="300" cy="132" rx="16" ry="8" />
      <ellipse cx="300" cy="348" rx="16" ry="8" />
      {/* wheels */}
      <rect x="168" y="128" width="64" height="14" rx="5" className="bp-wheel" />
      <rect x="168" y="338" width="64" height="14" rx="5" className="bp-wheel" />
      <rect x="572" y="128" width="64" height="14" rx="5" className="bp-wheel" />
      <rect x="572" y="338" width="64" height="14" rx="5" className="bp-wheel" />
      {/* lights */}
      <path d="M100,176 C110,166 122,160 136,158 M100,304 C110,314 122,320 136,322" className="bp-thin" />
      <path d="M704,180 L712,206 M704,300 L712,274" className="bp-thin" />
    </g>
  )
}
