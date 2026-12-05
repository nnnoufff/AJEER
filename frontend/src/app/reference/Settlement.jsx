// Member 4 — REFERENCE design for the settlement page (owner: Hassan, src/settlement/).
// Amounts stay marked as preliminary until Taqdeer returns the final amount (S06).
import { useState } from 'react'
import { Icon, PageHead, useCountUp, useInView, useReveal } from '../../ui/index.js'
import { SETTLE_ITEMS, STEPS } from './data.js'
import './reference.css'

export default function Settlement() {
  const [ref, seen] = useInView(0.2)
  const min = useCountUp(350, seen)
  const max = useCountUp(600, seen, 1300)
  const [open, setOpen] = useState(2)
  const [decision, setDecision] = useState(null)
  useReveal()

  return (
    <>
      <PageHead eyebrow="عقد R-2026-0412" title="المخالصة" lead="مبدئية حتى يوصل تقرير تقدير. افتح أي بند عشان تشوف من وين جا الرقم." />

      <div className="aj-wrap aj-settle" ref={ref}>
        <div data-reveal>
          <p className="aj-muted">المبلغ المتوقع عليك</p>
          <p className="aj-amount" aria-label="من 350 إلى 600 ريال">
            {min} – {max} <small>ريال</small>
          </p>
          <ol className={`aj-steps ${seen ? 'run' : ''}`}>
            {STEPS.map((s, n) => (
              <li key={s.label} className={s.state} style={{ '--d': `${n * 200}ms` }}>
                <span className="aj-step-dot">{s.state === 'done' && Icon.check}</span>
                <span>{s.label}</span>
                {s.note && <span className="aj-muted aj-small">{s.note}</span>}
              </li>
            ))}
          </ol>
        </div>

        <div data-reveal>
          <ul className="aj-acc">
            {SETTLE_ITEMS.map((it, n) => (
              <li key={it.label} className={open === n ? 'open' : ''}>
                <button type="button" aria-expanded={open === n} onClick={() => setOpen(open === n ? -1 : n)}>
                  <span className="aj-muted">{it.label}</span>
                  <span className="aj-acc-v">{it.value}</span>
                  <span className="aj-acc-i">{Icon.plus}</span>
                </button>
                <div className="aj-acc-body"><p>{it.clause}</p></div>
              </li>
            ))}
          </ul>

          {decision ? (
            <div className="aj-note" role="status">
              <p>{decision === 'ok' ? 'تم تسجيل موافقتك. بنرسل لك المبلغ النهائي أول ما يوصل التقرير.' : 'تم فتح اعتراض. موظف المكتب بيراجع الصور ويرد عليك.'}</p>
              <button type="button" className="aj-link" onClick={() => setDecision(null)}>تراجع</button>
            </div>
          ) : (
            <div className="aj-actions">
              <button type="button" className="aj-btn aj-btn-ink" onClick={() => setDecision('ok')}>أوافق</button>
              <button type="button" className="aj-btn aj-btn-ghost" onClick={() => setDecision('no')}>أعترض</button>
            </div>
          )}
        </div>
      </div>
    </>
  )
}
