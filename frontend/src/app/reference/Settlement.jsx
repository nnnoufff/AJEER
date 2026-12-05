// Member 4 — REFERENCE design for the return report (owner: Hassan, src/settlement/Settlement.jsx).
// Shows a report in status awaiting_renter: the office approved it; the renter pays (accepts) or disputes.
// Real page: getReport / pay(rentalId, 'return_report') / disputeReport in src/api/gateway.js.
import { useState } from 'react'
import { Icon, PageHead, useCountUp, useInView, useReveal } from '../../ui/index.js'
import { RENTER_AMOUNT, SETTLE_ITEMS, STEPS } from './data.js'
import './reference.css'

export default function Settlement() {
  const [ref, seen] = useInView(0.2)
  const amount = useCountUp(RENTER_AMOUNT, seen)
  const [open, setOpen] = useState(1)
  const [decision, setDecision] = useState(null)
  useReveal()

  return (
    <>
      <PageHead eyebrow="عقد R-2026-0412" title="تقرير الإرجاع" lead="اعتمده موظف المكتب. افتح أي بند عشان تشوف من وين جا الرقم، ثم ادفع أو اعترض." />

      <div className="aj-wrap aj-settle" ref={ref}>
        <div data-reveal>
          <p className="aj-muted">المبلغ عليك</p>
          <p className="aj-amount" aria-label={`${RENTER_AMOUNT.toLocaleString('en-US')} ريال`}>
            {amount.toLocaleString('en-US')} <small>ريال</small>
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
              <p>{decision === 'ok' ? 'تم الدفع (تجريبي) وتقفل التقرير. بعدها يتقفل العقد في تأجير.' : 'تم تسجيل اعتراضك. المكتب بيراجع الصور ويتواصل معك.'}</p>
              <button type="button" className="aj-link" onClick={() => setDecision(null)}>تراجع</button>
            </div>
          ) : (
            <div className="aj-actions">
              <button type="button" className="aj-btn aj-btn-ink" onClick={() => setDecision('ok')}>أوافق وأدفع</button>
              <button type="button" className="aj-btn aj-btn-ghost" onClick={() => setDecision('no')}>أعترض</button>
            </div>
          )}
        </div>
      </div>
    </>
  )
}
