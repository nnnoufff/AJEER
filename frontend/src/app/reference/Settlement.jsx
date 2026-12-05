// Member 4 — REFERENCE design for the settlement page (owner: Hassan, src/settlement/).
// Shows a claim in status staff_approved: Taqdeer amount in, staff approved, renter accepts or disputes.
// Real page: getClaim / acceptClaim / disputeClaim in src/api/gateway.js.
import { useState } from 'react'
import { Icon, PageHead, useCountUp, useInView, useReveal } from '../../ui/index.js'
import { RENTER_AMOUNT, SETTLE_ITEMS, STEPS } from './data.js'
import './reference.css'

export default function Settlement() {
  const [ref, seen] = useInView(0.2)
  const amount = useCountUp(RENTER_AMOUNT, seen)
  const [open, setOpen] = useState(2)
  const [decision, setDecision] = useState(null)
  useReveal()

  return (
    <>
      <PageHead eyebrow="عقد R-2026-0412" title="المخالصة" lead="اعتمدها موظف الفرع. افتح أي بند عشان تشوف من وين جا الرقم، ثم وافق أو اعترض." />

      <div className="aj-wrap aj-settle" ref={ref}>
        <div data-reveal>
          <p className="aj-muted">المبلغ عليك</p>
          <p className="aj-amount" aria-label={`${RENTER_AMOUNT} ريال`}>
            {amount} <small>ريال</small>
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
              <p>{decision === 'ok' ? 'تم تسجيل موافقتك وقفلنا المطالبة. بعدها يتقفل العقد في تأجير.' : 'تم تسجيل اعتراضك. موظف الفرع بيراجع الصور ويتواصل معك.'}</p>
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
