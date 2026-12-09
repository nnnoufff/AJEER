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

// The selected damage: pickup vs return photo with the camera's box, and what the decision service said.
function DamagePhotos({ item }) {
  const d = item.damage
  const st = DAMAGE_STATE[item.status]
  const dec = item.decision
  const tampered = item.photo_status === 'tampered'
  const box = [{ id: d.damage_id, bbox: d.bbox, tone: TONE[item.status], label: title(d) }]
  return (
    <>
      <div className="aj-rv-meta">
        <b>{title(d)}</b>
        <span className="aj-muted aj-small">{SEVERITY_LABEL[d.severity]} · ثقة الكاميرا {pct(d.confidence)}</span>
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
    </>
  )
}

// The bar under the panels: the repair cost from the workshop for the selected damage, confirm or reject it.
function DamageBar({ item, busy, onReview }) {
  const [cost, setCost] = useState(item.repair_cost_sar ?? '')
  const tampered = item.photo_status === 'tampered'
  if (tampered) {
    if (item.status === 'rejected') return null
    return (
      <section className="aj-card aj-rv-bar">
        <p className="aj-small aj-warn-t">{Icon.alert} الصورة تغيّرت بعد الرفع: استبعد هذا الضرر.</p>
        <button type="button" className="aj-btn aj-btn-danger" disabled={busy} onClick={() => onReview(false)}>استبعد</button>
      </section>
    )
  }
  if (item.status !== 'new' && item.status !== 'needs_confirmation') return null
  return (
    <section className="aj-card aj-rv-bar">
      <label className="aj-rv-cost">
        <span>{Icon.key}<b>تكلفة الإصلاح</b></span>
        <span className="aj-rv-input">
          <input className="aj-input" type="number" min="0" inputMode="numeric" value={cost} onChange={(e) => setCost(e.target.value)} placeholder="0" aria-describedby="cost-hint" />
          <span>ريال</span>
        </span>
      </label>
      <p id="cost-hint" className="aj-muted aj-small aj-rv-hint">
        {item.status === 'needs_confirmation' ? 'الكاميرا مو متأكدة: تأكد بنفسك قبل لا تحسبه. ' : ''}من فاتورة الورشة أو عرض السعر.
      </p>
      <div className="aj-btns">
        <button type="button" className="aj-btn aj-btn-ghost" disabled={busy} onClick={() => onReview(false)}>ليس ضرر</button>
        <button type="button" className="aj-btn aj-btn-ink" disabled={busy || cost === '' || Number(cost) < 0} onClick={() => onReview(true, Number(cost))}>{Icon.check} تأكيد الضرر</button>
      </div>
    </section>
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

  // The office is waiting for the renter (to pay or to dispute): the report follows it without reloading.
  const waitingRenter = state === 'ready' && rep && ['awaiting_renter', 'disputed'].includes(rep.status)
  useEffect(() => {
    if (!waitingRenter || busy) return undefined
    const t = setInterval(() => {
      if (document.hidden) return
      Promise.all([getRental(rentalId), getReport(rentalId)]).then(([r, report]) => {
        setRental(r)
        setRep((old) => (old && old.status === report.status && old.renter_total_sar === report.renter_total_sar ? old : report))
      }).catch(() => {})
    }, 5000)
    return () => clearInterval(t)
  }, [waitingRenter, busy, rentalId])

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

  const item = rep.damages.find((i) => i.damage.damage_id === sel) ?? rep.damages[0]
  const review = (i) => (confirmed, repairCost = null) => act(() => reviewDamage(rep.report_id, i.damage.damage_id, { confirmed, repairCost }))
  const reading = (a, b) => <><span className="num">{a}</span><span className="aj-muted">←</span><span className="num">{b}</span></>

  return (
    <>
      <div className="aj-rhead">
        <div>
          <nav className="aj-crumb aj-small" aria-label="المسار"><Link to="/office/bookings">الحجوزات</Link><span aria-hidden="true">‹</span><span>فحص المركبة</span></nav>
          <div className="aj-rhead-t"><h1>فحص المركبة</h1><Pill tone={st.tone}>{st.label}</Pill></div>
          <p className="aj-muted aj-small">{rental.car_make} {rental.car_model} <span aria-hidden="true">|</span> رقم الحجز: {rental.rental_id} <span aria-hidden="true">|</span> {rental.renter_name} · {fDate(rental.start_at)} – {fDate(rental.end_at)}</p>
        </div>
        <Link to="/office" className="aj-btn aj-btn-sm aj-btn-ghost">{Icon.arrow} عودة</Link>
      </div>

      <div className="aj-rv">
        <section className="aj-card aj-ocard aj-rv-photos">
          <div className="aj-ocard-h"><h2 className="aj-h4">صور المركبة</h2>{Icon.camera}</div>
          {rep.damages.length > 1 && (
            <div className="aj-rv-chips" role="tablist" aria-label="الأضرار">
              {rep.damages.map((i) => (
                <button key={i.damage.damage_id} type="button" role="tab" aria-selected={item === i} className={item === i ? 'on' : ''} onClick={() => setSel(i.damage.damage_id)}>
                  <span className={`dot ${TONE[i.status]}`} />{title(i.damage)}
                </button>
              ))}
            </div>
          )}
          {item ? <DamagePhotos item={item} /> : <p className="aj-muted aj-none">الكاميرا ما لقت أي ضرر جديد.</p>}
        </section>

        <section className="aj-card aj-ocard aj-rv-bp">
          <div className="aj-ocard-h"><h2 className="aj-h4">مخطط الأضرار</h2>{Icon.gauge}</div>
          <Blueprint dots={rep.damages.map((i) => ({ id: i.damage.damage_id, view: i.damage.view, tone: TONE[i.status] }))} selected={item?.damage.damage_id} onDot={setSel} />
          <ul className="aj-bp-legend aj-small aj-muted">
            <li><span className="dot new" />ضرر</li><li><span className="dot warn" />يحتاج تأكيد</li><li><span className="dot" />سابق أو مرفوض</li>
          </ul>
        </section>

        <aside className="aj-rv-side">
          <section className="aj-card aj-ocard">
            <div className="aj-ocard-h"><h2 className="aj-h4">القراءات</h2>{Icon.gauge}</div>
            <p className="aj-muted aj-small aj-rd-note">الاستلام ← الإرجاع</p>
            <div className="aj-rd"><span>{Icon.gauge} العداد</span><span>{reading(rental.pickup_odometer_km != null ? num(rental.pickup_odometer_km) : '—', rental.odometer_km != null ? `${num(rental.odometer_km)} كم` : '—')}</span></div>
            <div className="aj-rd"><span>{Icon.clock} الموعد</span><span>{reading(`${fDate(rental.end_at)} ${fTime(rental.end_at)}`, rental.received_at ? `${fDate(rental.received_at)} ${fTime(rental.received_at)}` : '—')}</span></div>
          </section>

          <section className="aj-card aj-ocard aj-sum">
            <div className="aj-ocard-h"><h2 className="aj-h4">على العميل</h2>{Icon.shield}</div>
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
                <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={!ready || busy} onClick={onApprove}>{Icon.check} اعتمد وأرسل للعميل</button>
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
        {editable && item && <DamageBar key={item.damage.damage_id} item={item} busy={busy} onReview={review(item)} />}
      </div>

    </>
  )
}
