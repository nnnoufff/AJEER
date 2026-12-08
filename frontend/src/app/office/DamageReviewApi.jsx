// Member 4 — the office's return report review on the gateway (VITE_DEMO=false). Pickup vs return photos with the
// camera's boxes (Member 1), the office enters the repair cost from the workshop invoice, the decision service
// (Member 3) caps the renter's share by the contract. Nothing is charged until the renter pays.
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { approveReport, getRental, getReport, resolveDispute, reviewDamage } from '../../api/gateway.js'
import { photoSrc } from '../../api/vision.js'
import Blueprint from '../../inspection/Blueprint.jsx'
import PhotoOverlay from '../../inspection/PhotoOverlay.jsx'
import { SEVERITY_LABEL, TYPE_LABEL, VIEW_LABEL, partLabel, pct } from '../../inspection/labels.js'
import { DAMAGE_STATE, fDate, fTime, num, OFFICE_REPORT_STATUS as REPORT_STATUS } from '../../demo/logic.js'
import { Empty, Field, Icon, Pill } from '../../ui/index.js'
import { errorMessage, loadOffice } from './officeApi.js'
import { useOffice } from './useOffice.js'
import '../../inspection/inspection.css'

const TONE = { new: 'bad', confirmed: 'bad', needs_confirmation: 'warn', pre_existing: 'old', rejected: 'old' }
const FEE_LABEL = { late_return: 'تأخير في الإرجاع', fuel: 'الوقود', extra_km: 'كيلومترات زيادة', extend: 'تمديد', early_return: 'إرجاع مبكر' }
const chargeable = (i) => (i.status === 'new' || i.status === 'confirmed') && i.photo_status === 'verified'
// Same rule as backend lifecycle.can_approve.
const canApprove = (items) => items.every((i) => i.status !== 'needs_confirmation'
  && (!chargeable(i) || i.decision?.renter_amount_sar != null))
const title = (d) => `${TYPE_LABEL[d.type] ?? d.type} — ${partLabel(d.part)}`

function DamageCard({ item, open, editable, busy, onSelect, onReview }) {
  const d = item.damage
  const [cost, setCost] = useState(item.repair_cost_sar ?? '')
  const st = DAMAGE_STATE[item.status]
  const dec = item.decision
  const tampered = item.photo_status === 'tampered'
  const box = [{ id: d.damage_id, bbox: d.bbox, tone: TONE[item.status], label: title(d) }]
  return (
    <article className={`aj-dcard ${open ? 'on' : ''}`} onClick={onSelect}>
      <div className="aj-dcard-h">
        <div><b>{title(d)}</b><span className="aj-muted aj-small"> · {SEVERITY_LABEL[d.severity]} · ثقة {pct(d.confidence)}</span></div>
        <Pill tone={st.tone}>{st.label}</Pill>
      </div>
      <div className="aj-shots">
        <PhotoOverlay src={photoSrc(d.photo_before)} alt={`صورة الاستلام — ${VIEW_LABEL[d.view]}`} tag="الاستلام"
          boxes={item.status === 'pre_existing' ? box : []} fallback="ما فيه صورة استلام لهذي الزاوية" />
        <PhotoOverlay src={photoSrc(d.photo_after)} alt={`صورة الإرجاع — ${VIEW_LABEL[d.view]}`} tag="الإرجاع" boxes={box} />
      </div>

      {tampered && <p className="aj-small aj-warn-t">{Icon.alert} الصورة تغيّرت بعد الرفع، فما تنحسب.</p>}
      {item.status === 'pre_existing' && <p className="aj-muted aj-small">موجود في صور الاستلام، فما ينحسب على العميل.</p>}
      {item.status === 'rejected' && <p className="aj-muted aj-small">رفضته. ما ينحسب على العميل.</p>}
      {chargeable(item) && dec?.renter_amount_sar != null && (
        <p className="aj-small">
          تكلفة الإصلاح {num(item.repair_cost_sar)} · على العميل <b>{num(dec.renter_amount_sar)} ريال</b>
          {dec.insurer_amount_sar > 0 && <span className="aj-muted"> · الباقي على التأمين</span>}
        </p>
      )}
      {chargeable(item) && dec?.clause && <p className="aj-clause-q aj-small"><b>{dec.clause.ref}</b> {dec.clause.text}</p>}
      {chargeable(item) && dec && !dec.clause && <p className="aj-muted aj-small">ما فيه بند لهالحالة. راجعه.</p>}

      {editable && !tampered && (item.status === 'new' || item.status === 'needs_confirmation') && (
        <div className="aj-dcard-act" onClick={(e) => e.stopPropagation()}>
          {item.status === 'needs_confirmation' && <p className="aj-small aj-warn-t">{Icon.alert} الكاميرا مو متأكدة. تأكد بنفسك قبل لا تحسبه.</p>}
          <Field label="تكلفة الإصلاح (ريال)" hint="من فاتورة الورشة أو عرض السعر">
            <input className="aj-input" type="number" min="0" inputMode="numeric" value={cost} onChange={(e) => setCost(e.target.value)} placeholder="0" />
          </Field>
          <div className="aj-btns">
            <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" disabled={busy || cost === '' || Number(cost) < 0} onClick={() => onReview(true, Number(cost))}>تأكيد الضرر</button>
            <button type="button" className="aj-btn aj-btn-sm aj-btn-danger" disabled={busy} onClick={() => onReview(false)}>ليس ضرر</button>
          </div>
        </div>
      )}
      {editable && tampered && item.status !== 'rejected' && (
        <div className="aj-btns" onClick={(e) => e.stopPropagation()}>
          <button type="button" className="aj-btn aj-btn-sm aj-btn-danger" disabled={busy} onClick={() => onReview(false)}>استبعد</button>
        </div>
      )}
    </article>
  )
}

export default function DamageReviewApi() {
  const { rentalId } = useParams()
  const { office, toast } = useOffice()
  const go = useNavigate()
  const [rental, setRental] = useState(null)
  const [rep, setRep] = useState(null)
  const [state, setState] = useState('loading') // loading | ready | none | error
  const [busy, setBusy] = useState(false)
  const [sel, setSel] = useState(null)
  const [agreed, setAgreed] = useState('')

  useEffect(() => {
    let live = true
    Promise.all([getRental(rentalId), getReport(rentalId)])
      .then(([r, report]) => { if (live) { setRental(r); setRep(report); setState('ready') } })
      .catch((e) => { if (live) setState(e.status === 404 ? 'none' : 'error') })
    return () => { live = false }
  }, [rentalId])

  if (state === 'loading') return <p className="aj-muted aj-office-msg" role="status">جاري تحميل التقرير…</p>
  if (state !== 'ready') {
    return <Empty title={state === 'none' ? 'ما فيه تقرير لهالحجز' : 'تعذّر تحميل التقرير'} action={<Link to="/office/bookings" className="aj-btn aj-btn-ink">الحجوزات</Link>} />
  }

  const editable = rep.status === 'awaiting_office_review'
  const st = REPORT_STATUS[rep.status]
  const ready = canApprove(rep.damages)
  const charged = rep.damages.filter((i) => chargeable(i) && i.decision?.renter_amount_sar > 0)

  const act = async (call, ok) => {
    setBusy(true)
    try {
      const report = await call()
      setRep(report)
      if (ok) toast(ok(report))
      loadOffice(office.id) // the bookings list and the counters follow
      return report
    } catch (e) {
      toast(errorMessage(e))
      return null
    } finally {
      setBusy(false)
    }
  }
  const onApprove = async () => {
    const r = await act(() => approveReport(rep.report_id),
      (x) => (x.status === 'closed' ? 'تم الاعتماد. ما فيه مبالغ، وتقفل العقد' : 'تم الاعتماد، وانرسل التقرير للعميل'))
    if (r) go('/office')
  }
  const onResolve = async (amount) => {
    const r = await act(() => resolveDispute(rep.report_id, amount),
      (x) => (x.status === 'closed' ? 'أسقطت المطالبة، وانقفل العقد' : 'انرسل المبلغ الجديد للعميل'))
    if (r) go('/office')
  }

  return (
    <>
      <Link to="/office" className="aj-back">{Icon.back} الرئيسية</Link>
      <div className="aj-title-row">
        <div>
          <p className="aj-eyebrow">{rental.rental_id} · {rental.renter_name} · {fDate(rental.start_at)} – {fDate(rental.end_at)}</p>
          <h1 className="aj-h2">مراجعة {rental.car_make} {rental.car_model}</h1>
        </div>
        <Pill tone={st.tone}>{st.label}</Pill>
      </div>

      <div className="aj-review">
        <div className="aj-review-main">
          <section className="aj-card">
            <div className="aj-card-h"><h2 className="aj-h4">اللي لقته الكاميرا</h2></div>
            <Blueprint dots={rep.damages.map((i) => ({ id: i.damage.damage_id, view: i.damage.view, tone: TONE[i.status] }))} selected={sel} onDot={setSel} />
            <ul className="aj-bp-legend aj-small aj-muted">
              <li><span className="dot new" />جديد</li><li><span className="dot warn" />يحتاج تأكيد</li><li><span className="dot" />سابق أو مرفوض</li>
            </ul>
          </section>
          {rep.damages.length === 0 && <section className="aj-card"><p className="aj-muted aj-none">الكاميرا ما لقت أي ضرر جديد.</p></section>}
          {rep.damages.map((i) => (
            <DamageCard key={i.damage.damage_id} item={i} open={sel === i.damage.damage_id} editable={editable} busy={busy}
              onSelect={() => setSel(i.damage.damage_id)}
              onReview={(confirmed, repairCost = null) => act(() => reviewDamage(rep.report_id, i.damage.damage_id, { confirmed, repairCost }))} />
          ))}
        </div>

        <aside className="aj-review-side">
          <section className="aj-card">
            <h2 className="aj-h4">القراءات</h2>
            <table className="aj-table aj-readings">
              <thead><tr><th /><th>الاستلام</th><th>الإرجاع</th></tr></thead>
              <tbody>
                <tr><td>العداد</td><td className="num">{rental.pickup_odometer_km != null ? num(rental.pickup_odometer_km) : '—'}</td><td className="num">{rental.odometer_km != null ? num(rental.odometer_km) : '—'}</td></tr>
                <tr><td>الوقود</td><td className="num">{rental.pickup_fuel_eighths != null ? `${rental.pickup_fuel_eighths}/8` : '—'}</td><td className="num">{rental.fuel_eighths != null ? `${rental.fuel_eighths}/8` : '—'}</td></tr>
                <tr><td>الموعد</td><td className="num">{fDate(rental.end_at)} {fTime(rental.end_at)}</td><td className="num">{rental.received_at ? `${fDate(rental.received_at)} ${fTime(rental.received_at)}` : '—'}</td></tr>
              </tbody>
            </table>
          </section>

          <section className="aj-card aj-sum">
            <h2 className="aj-h4">على العميل</h2>
            {charged.map((i) => <div key={i.damage.damage_id} className="aj-kv"><span>{title(i.damage)}</span><span>{num(i.decision.renter_amount_sar)}</span></div>)}
            {rep.fees.map((f) => (
              <div key={f.kind}>
                <div className="aj-kv"><span>{FEE_LABEL[f.kind] ?? f.kind}</span><span>{num(f.amount_sar)}</span></div>
                {f.breakdown.map((t) => <p key={t} className="aj-muted aj-small aj-fee-note">{t}</p>)}
              </div>
            ))}
            <div className="aj-kv total"><span>الإجمالي</span><span>{num(rep.renter_total_sar)} ريال</span></div>

            {editable ? (
              <>
                <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={!ready || busy} onClick={onApprove}>اعتمد وأرسل للعميل</button>
                {!ready && <p className="aj-muted aj-small aj-center">أكّد أو ارفض كل ضرر</p>}
              </>
            ) : rep.status === 'disputed' ? (
              <div className="aj-dispute">
                <p className="aj-small">اعتراض العميل: “{rep.dispute_reason}”</p>
                <Field label="المبلغ المتفق عليه">
                  <input className="aj-input" type="number" min="0" max={rep.renter_total_sar} inputMode="numeric" value={agreed}
                    onChange={(e) => setAgreed(e.target.value)} placeholder={String(rep.renter_total_sar)} />
                </Field>
                <button type="button" className="aj-btn aj-btn-ink aj-btn-block"
                  disabled={busy || agreed === '' || Number(agreed) <= 0 || Number(agreed) > rep.renter_total_sar}
                  onClick={() => onResolve(Number(agreed))}>أرسل للعميل</button>
                <button type="button" className="aj-btn aj-btn-ghost aj-btn-block" disabled={busy} onClick={() => onResolve(0)}>أسقط المطالبة</button>
              </div>
            ) : null}
          </section>
        </aside>
      </div>
    </>
  )
}
