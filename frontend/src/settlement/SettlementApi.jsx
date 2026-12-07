// Member 3 — return report from the API (VITE_DEMO=false): GET /rentals/{id}/report and GET /rentals/{id}.
// Renter pays (POST /payments, purpose return_report) or disputes with a reason (POST /reports/{id}/dispute).
// Every amount opens its reason and clause. AJEER never estimates a repair cost: the office entered it.
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Empty, Field, Icon, Modal, Pill } from '../ui/index.js'
import { disputeReport, getRental, getReport, pay } from '../api/gateway.js'
import { DAMAGE_STATE, fRange, num, REPORT_STATUS } from '../demo/logic.js'
import { Line } from './Settlement.jsx'
import './report.css'

const TYPE = { scratch: 'خدش', dent: 'صدمة', crack: 'شرخ', broken_glass: 'زجاج مكسور', broken_lamp: 'إضاءة مكسورة', paint_damage: 'ضرر في الطلاء' }
const SIDE = { left: 'الأيسر', right: 'الأيمن' }
const PART = {
  front_bumper: 'الصدام الأمامي', rear_bumper: 'الصدام الخلفي', hood: 'الكبوت', trunk: 'الشنطة', roof: 'السقف',
  front_door: 'الباب الأمامي', rear_door: 'الباب الخلفي', fender: 'الرفرف', mirror: 'المراية', windshield: 'الزجاج الأمامي',
  headlight: 'الشمعة الأمامية', taillight: 'الشمعة الخلفية', wheel: 'الجنط',
}
// "rear_door_left" -> "الباب الخلفي الأيسر"; unknown parts fall back to the raw name.
export function partLabel(part = '') {
  const m = part.match(/^(.*)_(left|right)$/)
  const base = m ? m[1] : part
  return PART[base] ? `${PART[base]}${m ? ` ${SIDE[m[2]]}` : ''}` : part.replaceAll('_', ' ')
}
const FEE = { late_return: 'تأخير في الإرجاع', fuel: 'وقود ناقص', extra_km: 'كيلومترات زيادة', extend: 'تمديد', early_return: 'إرجاع مبكر' }
const CHARGEABLE = ['new', 'confirmed']

function damageLine(d) {
  const dec = d.decision
  const tampered = d.photo_status === 'tampered'
  const state = DAMAGE_STATE[d.status] ?? { label: d.status, tone: '' }
  let why
  if (tampered) why = 'الصورة ما اجتازت فحص التوثيق، فما ينحسب عليك هالضرر.'
  else if (d.status === 'pre_existing') why = 'موجود في صور الاستلام، فما ينحسب عليك.'
  else if (d.status === 'rejected') why = `ثقة الكاميرا ${Math.round(d.damage.confidence * 100)}٪. راجعه المكتب ورفضه.`
  else if (d.status === 'needs_confirmation') why = 'المكتب يراجعه. ما ينحسب عليك إلا إذا أكّده.'
  else if (d.repair_cost_sar == null) why = `بانتظار تكلفة الإصلاح من المكتب.${dec?.renter_cap_sar != null ? ` أقصى مبلغ عليك حسب عقدك ${num(dec.renter_cap_sar)} ريال.` : ''}`
  else {
    why = `ظهر في صور الإرجاع وما كان في الاستلام. تكلفة الإصلاح من فاتورة المكتب ${num(d.repair_cost_sar)} ريال`
    why += dec?.renter_cap_sar != null ? `، وعليك الحد الأقصى في عقدك ${num(dec.renter_cap_sar)} ريال فقط${dec.insurer_amount_sar ? `، والباقي ${num(dec.insurer_amount_sar)} ريال على التأمين` : ''}.` : '، وعقدك ما فيه حد أقصى.'
  }
  if (dec?.needs_staff_review) why += ' موظف يراجع البند قبل الدفع.'
  const charged = !tampered && CHARGEABLE.includes(d.status)
  const amount = !charged ? '0 ريال' : dec?.renter_amount_sar == null ? '—' : `${num(dec.renter_amount_sar)} ريال`
  return {
    key: d.damage.damage_id,
    title: `${TYPE[d.damage.type] ?? d.damage.type} — ${partLabel(d.damage.part)}`,
    tag: <Pill tone={tampered ? 'bad' : state.tone}>{tampered ? 'صورة غير موثّقة' : state.label}</Pill>,
    amount, why, clause: charged ? dec?.clause : null,
  }
}

function feeLine(f, n) {
  return { key: `fee-${f.kind}-${n}`, title: FEE[f.kind] ?? f.kind, amount: `${num(f.amount_sar)} ريال`, why: f.breakdown.join(' · '), clause: f.clause }
}

export default function SettlementApi() {
  const { rentalId } = useParams()
  const [rental, setRental] = useState(null)
  const [rep, setRep] = useState(null)
  const [error, setError] = useState(null)
  const [open, setOpen] = useState(0)
  const [modal, setModal] = useState(null) // pay | dispute
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [paid, setPaid] = useState(false)

  const load = useCallback(() => {
    Promise.all([getRental(rentalId), getReport(rentalId)])
      .then(([r, rp]) => { setRental(r); setRep(rp) })
      .catch(setError)
  }, [rentalId])
  useEffect(load, [load])

  if (error) return <div className="aj-wrap aj-section"><Empty title="ما فيه تقرير لهالحجز" text="أو تعذّر الاتصال بالخادم." action={<Link to="/my/bookings" className="aj-btn aj-btn-ink">حجوزاتي</Link>} /></div>
  if (!rep || !rental) return <div className="aj-wrap aj-section"><p className="aj-muted" role="status">جاري التحميل…</p></div>

  const status = paid ? 'closed' : rep.status
  const st = REPORT_STATUS[status] ?? { label: status, tone: '' }
  const lines = [...rep.damages.map(damageLine), ...rep.fees.map(feeLine)]
  const total = rep.renter_total_sar

  const doPay = () => {
    setBusy(true)
    pay(rental.rental_id, 'return_report')
      .then((p) => { if (p.status === 'paid') setPaid(true); setModal(null); load() })
      .catch(() => setError(new Error('payment')))
      .finally(() => setBusy(false))
  }
  const doDispute = () => {
    setBusy(true)
    disputeReport(rep.report_id, reason.trim())
      .then((r) => { setRep(r); setModal(null) })
      .finally(() => setBusy(false))
  }

  return (
    <div className="aj-wrap aj-section aj-report">
      <Link to="/my/bookings" className="aj-back">{Icon.back} حجوزاتي</Link>
      <div className="aj-report-grid">
        <div>
          <p className="aj-eyebrow">{rental.car_make} {rental.car_model} {rental.car_year} · {rental.company_name} · {fRange(rental.start_at, rental.end_at)}</p>
          <h1 className="aj-h2">تقرير الإرجاع</h1>
          <p className="aj-muted aj-report-l">المبلغ عليك</p>
          <p className="aj-amount">{num(total)} <small>ريال</small></p>
          <Pill tone={st.tone}>{st.label}</Pill>

          {status === 'awaiting_renter' && (
            <div className="aj-btns aj-report-actions">
              <button type="button" className="aj-btn aj-btn-ink" onClick={() => setModal('pay')}>أوافق وأدفع</button>
              <button type="button" className="aj-btn aj-btn-ghost" onClick={() => setModal('dispute')}>أعترض</button>
            </div>
          )}
          {status === 'closed' && <p className="aj-ok-note">{Icon.check} تم الدفع وتقفل العقد في تأجير.</p>}
          {status === 'disputed' && <p className="aj-muted">اعتراضك: “{rep.dispute_reason}”. المكتب بيتواصل معك.</p>}
          {status === 'awaiting_office_review' && <p className="aj-muted">المكتب يراجع السيارة. يوصلك إشعار إذا خلص.</p>}
        </div>

        <ul className="aj-lines">
          {lines.map((l, n) => <Line key={l.key} {...l} open={open === n} onToggle={() => setOpen(open === n ? -1 : n)} />)}
          <li className="aj-lines-total"><span>الإجمالي</span><span>{num(total)} ريال</span></li>
        </ul>
      </div>

      {modal === 'pay' && (
        <Modal title="الدفع" onClose={() => setModal(null)}>
          <div className="aj-kv total"><span>المبلغ</span><span>{num(total)} ريال</span></div>
          <p className="aj-muted aj-small">{Icon.lock} دفع تجريبي: ما ينخصم أي مبلغ</p>
          <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={busy} onClick={doPay}>{busy ? 'جاري الدفع…' : 'ادفع بمدى'}</button>
        </Modal>
      )}
      {modal === 'dispute' && (
        <Modal title="اعتراض على التقرير" onClose={() => setModal(null)}>
          <p className="aj-muted aj-small">إذا ما اتفقتوا على تقدير الضرر، لائحة الهيئة (المادة 56) تلزم المكتب يقدّره عن طريق جهة تقييم معتمدة من الهيئة السعودية للمقيمين المعتمدين، والمتسبب بالضرر يتحمل تكلفة التقرير.</p>
          <Field label="وش السبب؟"><textarea className="aj-input" value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
          <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={!reason.trim() || busy} onClick={doDispute}>أرسل الاعتراض</button>
        </Modal>
      )}
    </div>
  )
}
