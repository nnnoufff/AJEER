// Member 4 — REFERENCE design for the pickup/return inspection pages (owner: Sulaiman, src/inspection/).
// Damage statuses: new, pre-existing, low confidence (low confidence is never charged until staff confirm, S13).
import { useState } from 'react'
import { BLUEPRINT_VIEWS as VIEWS, CarOutline, Icon, PageHead, useReveal } from '../../ui/index.js'
import { DAMAGES, img } from './data.js'
import './reference.css'

const TAG = { new: ['جديد', 'bad'], pre_existing: ['سابق', ''], needs_confirmation: ['يحتاج تأكيد', 'warn'] }
const SHOT = { pickup: 'photo-1650530579355-7ad9d4766043', return: 'photo-1654688554491-69d21d38fb91' }

export default function Inspection() {
  const [stage, setStage] = useState('return')
  const [view, setView] = useState('left')
  const [sel, setSel] = useState('d1')
  useReveal()

  const damages = DAMAGES.filter((d) => stage === 'return' || !d.isNew)
  const v = VIEWS.find((x) => x.id === view)
  const inView = damages.filter((d) => d.view === view)
  const pick = (d) => { setSel(d.id); setView(d.view) }
  const switchStage = (s) => {
    setStage(s)
    if (s === 'pickup') { setSel('d2'); setView('front_right') } else { setSel('d1'); setView('left') }
  }

  return (
    <>
      <PageHead eyebrow="عقد R-2026-0412 • تويوتا لاندكروزر 2022" title="الفحص" lead="اضغط على أي زاوية أو ضرر في المخطط عشان تشوف الصورة وبياناتها.">
        <div className="aj-seg" role="group" aria-label="المرحلة" data-reveal>
          <button type="button" className={stage === 'pickup' ? 'on' : ''} aria-pressed={stage === 'pickup'} onClick={() => switchStage('pickup')}>الاستلام</button>
          <button type="button" className={stage === 'return' ? 'on' : ''} aria-pressed={stage === 'return'} onClick={() => switchStage('return')}>التسليم</button>
        </div>
      </PageHead>

      <div className="aj-wrap aj-insp">
        <div className="aj-panel" data-reveal>
          <svg viewBox="0 0 800 540" className="aj-bp" role="img" aria-label="مخطط السيارة من الأعلى">
            <CarOutline />
            <text x="64" y="520" className="bp-axis">الأمام</text>
            <text x="736" y="520" className="bp-axis" textAnchor="end">الخلف</text>
            {VIEWS.map((p) => (
              <g key={p.id} className={`bp-view ${view === p.id ? 'on' : ''}`} transform={`translate(${p.x} ${p.y})`} onClick={() => setView(p.id)}>
                <circle r="24" className="bp-hit" />
                <circle r="8" className="bp-view-dot" />
              </g>
            ))}
            {damages.map((d) => (
              <g key={d.id} className={`bp-dmg ${sel === d.id ? 'on' : ''}`} onClick={() => pick(d)}>
                {d.status === 'new' && <circle cx={d.x} cy={d.y} r="22" className="bp-pulse" />}
                <circle cx={d.x} cy={d.y} r="10" className={`bp-dmg-dot ${d.status === 'new' ? 'new' : d.status === 'needs_confirmation' ? 'warn' : ''}`} />
              </g>
            ))}
          </svg>
          <div className="aj-views" role="group" aria-label="الزاوية">
            {VIEWS.map((p) => (
              <button key={p.id} type="button" className={view === p.id ? 'on' : ''} aria-pressed={view === p.id} onClick={() => setView(p.id)}>{p.label}</button>
            ))}
          </div>
        </div>

        <aside className="aj-insp-side" data-reveal>
          <div className="aj-shot">
            <img key={`${stage}-${view}`} src={img(SHOT[stage], 900)} alt={`صورة ${v.label} — ${stage === 'pickup' ? 'الاستلام' : 'التسليم'}`} />
            <span className="aj-shot-tag">{Icon.lock} {v.label}</span>
          </div>
          <dl className="aj-meta">
            <div><dt>الوقت</dt><dd>{stage === 'pickup' ? '12 ديسمبر • 10:42 ص' : '15 ديسمبر • 6:18 م'}</dd></div>
            <div><dt>الموقع</dt><dd dir="ltr">24.7136, 46.6753</dd></div>
            <div><dt>البصمة</dt><dd><span dir="ltr">sha256 9f2c…a41e</span> • سليمة</dd></div>
            <div><dt>الصور</dt><dd>8 من 8</dd></div>
          </dl>

          <h2 className="aj-h4 aj-side-h">الأضرار{inView.length ? ` — ${v.label}` : ''}</h2>
          <ul className="aj-dlist">
            {(inView.length ? inView : damages).map((d) => (
              <li key={d.id}>
                <button type="button" className={sel === d.id ? 'on' : ''} onClick={() => pick(d)}>
                  <span className={`aj-tag ${TAG[d.status][1]}`}>{TAG[d.status][0]}</span>
                  <span>{d.type} — {d.part}</span>
                  <span className="aj-muted aj-small">{d.severity} • ثقة {d.conf}٪</span>
                </button>
              </li>
            ))}
          </ul>
        </aside>
      </div>
    </>
  )
}
