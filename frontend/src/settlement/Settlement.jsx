// Member 3 — return report for the renter: every amount with its reason and clause; pay or dispute.
// AJEER never estimates a repair cost: the office entered it, and the contract caps the renter's share.
import { lazy, Suspense, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Empty, Field, Icon, Modal, Pill } from '../ui/index.js'
import { DAMAGE_STATE, fRange, num, officeOf, reportOf, REPORT_STATUS } from '../demo/logic.js'
import { useDemo } from '../demo/store.jsx'
import './report.css'

// VITE_DEMO=true (default): the demo store, no backend. VITE_DEMO=false: the gateway API (SettlementApi.jsx).
const DEMO = (import.meta.env.VITE_DEMO ?? 'true') === 'true'
const SettlementApi = lazy(() => import('./SettlementApi.jsx'))

export function Line({ title, amount, why, clause, tag, open, onToggle }) {
  return (
    <li className={open ? 'open' : ''}>
      <button type="button" aria-expanded={open} onClick={onToggle}>
        <span className="aj-line-t">{tag}{title}</span>
        <span className="aj-line-a">{amount}</span>
        <span className="aj-acc-i">{Icon.plus}</span>
      </button>
      <div className="aj-acc-body"><div>
        {why && <p>{why}</p>}
        {clause && <p className="aj-clause-q"><b>{clause.ref}</b> {clause.text}</p>}
      </div></div>
    </li>
  )
}

export default function Settlement() {
  if (!DEMO) return <Suspense fallback={null}><SettlementApi /></Suspense>
  return <SettlementDemo />
}

function SettlementDemo() {
  const { rentalId } = useParams()
  const { bookings, cars, payReport, dispute } = useDemo()
  const [open, setOpen] = useState(0)
  const [modal, setModal] = useState(null) // pay | dispute
  const [reason, setReason] = useState('')
  const [paying, setPaying] = useState(false)
  const b = bookings.find((x) => x.id === rentalId)
  const rep = b && reportOf(b)
  if (!rep) return <div className="aj-wrap aj-section"><Empty title="ما فيه تقرير لهالحجز" action={<Link to="/my/bookings" className="aj-btn aj-btn-ink">حجوزاتي</Link>} /></div>

  const car = cars.find((c) => c.id === b.car)
  const office = officeOf(car.office)
  const st = REPORT_STATUS[rep.status]
  const lines = [
    ...rep.damages.map((d) => {
      const dec = d.decision
      const why = d.state === 'pre_existing' ? 'موجود في صور الاستلام، فما ينحسب عليك.'
        : d.state === 'rejected' ? `ثقة الكاميرا ${Math.round(d.conf * 100)}٪. راجعه المكتب ورفضه.`
          : d.state === 'needs_confirmation' ? 'المكتب يراجعه.'
            : `ظهر في صور الإرجاع وما كان في الاستلام. تكلفة الإصلاح من فاتورة المكتب ${num(d.cost ?? 0)} ريال${dec.cap ? `، وعليك الحد الأقصى في عقدك فقط` : ''}.`
      return {
        title: `${d.type} — ${d.part}`, tag: <Pill tone={DAMAGE_STATE[d.state].tone}>{DAMAGE_STATE[d.state].label}</Pill>,
        amount: dec.amount == null ? '—' : `${num(dec.amount)} ريال`, why, clause: dec.amount ? dec.clause : null,
      }
    }),
    ...rep.fees.map((f) => ({ title: f.label, amount: `${num(f.amount)} ريال`, clause: f.clause })),
  ]

  const pay = () => { setPaying(true); setTimeout(() => { payReport(b.id, rep.total); setPaying(false); setModal(null) }, 1100) }

  return (
    <div className="aj-wrap aj-section aj-report">
      <Link to="/my/bookings" className="aj-back">{Icon.back} حجوزاتي</Link>
      <div className="aj-report-grid">
        <div>
          <p className="aj-eyebrow">{car.name} {car.year} · {office.name} · {fRange(b.start, b.end)}</p>
          <h1 className="aj-h2">تقرير الإرجاع</h1>
          <p className="aj-muted aj-report-l">المبلغ عليك</p>
          <p className="aj-amount">{num(rep.total)} <small>ريال</small></p>
          <Pill tone={st.tone}>{st.label}</Pill>

          {rep.status === 'awaiting_renter' && (
            <div className="aj-btns aj-report-actions">
              <button type="button" className="aj-btn aj-btn-ink" onClick={() => setModal('pay')}>أوافق وأدفع</button>
              <button type="button" className="aj-btn aj-btn-ghost" onClick={() => setModal('dispute')}>أعترض</button>
            </div>
          )}
          {rep.status === 'closed' && <p className="aj-ok-note">{Icon.check} تم الدفع وتقفل العقد في تأجير.</p>}
          {rep.status === 'disputed' && <p className="aj-muted">اعتراضك: “{b.report.reason}”. المكتب بيتواصل معك.</p>}
          {rep.status === 'awaiting_office_review' && <p className="aj-muted">المكتب يراجع السيارة. يوصلك إشعار إذا خلص.</p>}
        </div>

        <ul className="aj-lines">
          {lines.map((l, n) => <Line key={l.title} {...l} open={open === n} onToggle={() => setOpen(open === n ? -1 : n)} />)}
          <li className="aj-lines-total"><span>الإجمالي</span><span>{num(rep.total)} ريال</span></li>
        </ul>
      </div>

      {modal === 'pay' && (
        <Modal title="الدفع" onClose={() => setModal(null)}>
          <div className="aj-kv total"><span>المبلغ</span><span>{num(rep.total)} ريال</span></div>
          <p className="aj-muted aj-small">{Icon.lock} دفع تجريبي: ما ينخصم أي مبلغ</p>
          <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={paying} onClick={pay}>{paying ? 'جاري الدفع…' : 'ادفع بمدى'}</button>
        </Modal>
      )}
      {modal === 'dispute' && (
        <Modal title="اعتراض على التقرير" onClose={() => setModal(null)}>
          <p className="aj-muted aj-small">إذا ما اتفقتوا على تقدير الضرر، لائحة الهيئة (المادة 56) تلزم المكتب يقدّره عن طريق جهة تقييم معتمدة من الهيئة السعودية للمقيمين المعتمدين، والمتسبب بالضرر يتحمل تكلفة التقرير.</p>
          <Field label="وش السبب؟"><textarea className="aj-input" value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
          <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={!reason.trim()} onClick={() => { dispute(b.id, reason.trim()); setModal(null) }}>أرسل الاعتراض</button>
        </Modal>
      )}
    </div>
  )
}
