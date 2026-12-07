// Member 4 — office reviews the return report: the camera's findings (Member 1), the office enters the repair
// cost from the workshop invoice, the rules (Member 3) cap the renter's share. Nothing is charged until approval.
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import Blueprint from '../../inspection/Blueprint.jsx'
import { img } from '../../demo/data.js'
import { DAMAGE_STATE, fDate, fTime, num, reportOf, OFFICE_REPORT_STATUS as REPORT_STATUS } from '../../demo/logic.js'
import { Empty, Field, Icon, Pill } from '../../ui/index.js'
import { config } from '../../api/config.js'
import DamageReviewApi from './DamageReviewApi.jsx'
import { useOffice } from './useOffice.js'

const TONE = { new: 'bad', confirmed: 'bad', needs_confirmation: 'warn', pre_existing: 'old', rejected: 'old' }

function Shot({ src, label, mark }) {
  return (
    <figure className="aj-shot">
      <img src={src} alt="" loading="lazy" />
      {mark && <span className="aj-shot-mark" style={{ left: `${mark.x}%`, top: `${mark.y}%` }} />}
      <figcaption>{label}</figcaption>
    </figure>
  )
}

function DamageCard({ d, photo, open, editable, onSelect, onConfirm, onReject }) {
  const [cost, setCost] = useState(d.cost ?? '')
  const st = DAMAGE_STATE[d.state]
  const dec = d.decision
  const before = d.state === 'pre_existing'
  return (
    <article className={`aj-dcard ${open ? 'on' : ''}`} onClick={onSelect}>
      <div className="aj-dcard-h">
        <div><b>{d.type} — {d.part}</b><span className="aj-muted aj-small"> · {d.severity} · ثقة {Math.round(d.conf * 100)}٪</span></div>
        <Pill tone={st.tone}>{st.label}</Pill>
      </div>
      <div className="aj-shots">
        <Shot src={photo} label="الاستلام" mark={before ? d.photo : null} />
        <Shot src={photo} label="الإرجاع" mark={d.photo} />
      </div>

      {before && <p className="aj-muted aj-small">موجود في صور الاستلام، فما ينحسب على العميل.</p>}
      {d.state === 'rejected' && <p className="aj-muted aj-small">رفضته. ما ينحسب على العميل.</p>}
      {d.state === 'confirmed' && (
        <p className="aj-small">تكلفة الإصلاح {num(d.cost)} · على العميل <b>{num(dec.amount)} ريال</b>{dec.insurer > 0 && <span className="aj-muted"> · الباقي على التأمين</span>}</p>
      )}
      {editable && (d.state === 'new' || d.state === 'needs_confirmation') && (
        <div className="aj-dcard-act" onClick={(e) => e.stopPropagation()}>
          {d.state === 'needs_confirmation' && <p className="aj-small aj-warn-t">{Icon.alert} الكاميرا مو متأكدة. تأكد بنفسك قبل لا تحسبه.</p>}
          <Field label="تكلفة الإصلاح (ريال)" hint="من فاتورة الورشة أو عرض السعر">
            <input className="aj-input" type="number" min="0" inputMode="numeric" value={cost} onChange={(e) => setCost(e.target.value)} placeholder="0" />
          </Field>
          <div className="aj-btns">
            <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" disabled={cost === '' || Number(cost) < 0} onClick={() => onConfirm(Number(cost))}>تأكيد الضرر</button>
            <button type="button" className="aj-btn aj-btn-sm aj-btn-danger" onClick={onReject}>ليس ضرر</button>
          </div>
        </div>
      )}
    </article>
  )
}

export default function DamageReview() {
  return config.demo ? <DamageReviewDemo /> : <DamageReviewApi />
}

function DamageReviewDemo() {
  const { rentalId } = useParams()
  const { bookings, reviewDamage, approve } = useOffice()
  const go = useNavigate()
  const [sel, setSel] = useState(null)
  const [carStatus, setCarStatus] = useState('available')
  const b = bookings.find((x) => x.id === rentalId)
  const rep = b && reportOf(b)
  if (!rep) return <Empty title="ما فيه تقرير لهالحجز" action={<Link to="/office/bookings" className="aj-btn aj-btn-ink">الحجوزات</Link>} />

  const car = b.carObj
  const editable = rep.status === 'awaiting_office_review'
  const st = REPORT_STATUS[rep.status]
  const photo = img(car.photo, 700)
  const pick = b.pickup ?? { km: rep.ret?.km ?? 0, fuel: 8 }

  return (
    <>
      <Link to="/office" className="aj-back">{Icon.back} الرئيسية</Link>
      <div className="aj-title-row">
        <div>
          <p className="aj-eyebrow">{b.id} · {b.renter} · {fDate(b.start)} – {fDate(b.end)}</p>
          <h1 className="aj-h2">مراجعة {car.name}</h1>
        </div>
        <Pill tone={st.tone}>{st.label}</Pill>
      </div>

      <div className="aj-review">
        <div className="aj-review-main">
          <section className="aj-card">
            <div className="aj-card-h"><h2 className="aj-h4">اللي لقته الكاميرا</h2><span className="aj-muted aj-small">مقارنة 8 صور استلام مع 8 صور إرجاع</span></div>
            <Blueprint dots={rep.damages.map((d) => ({ id: d.id, view: d.view, tone: TONE[d.state] }))} selected={sel} onDot={setSel} />
            <ul className="aj-bp-legend aj-small aj-muted">
              <li><span className="dot new" />جديد</li><li><span className="dot warn" />يحتاج تأكيد</li><li><span className="dot" />سابق أو مرفوض</li>
            </ul>
          </section>
          {rep.damages.map((d) => (
            <DamageCard key={d.id} d={d} photo={photo} open={sel === d.id} editable={editable} onSelect={() => setSel(d.id)}
              onConfirm={(cost) => reviewDamage(b.id, d.id, true, cost)} onReject={() => reviewDamage(b.id, d.id, false)} />
          ))}
        </div>

        <aside className="aj-review-side">
          <section className="aj-card">
            <h2 className="aj-h4">القراءات</h2>
            <table className="aj-table aj-readings">
              <thead><tr><th /><th>الاستلام</th><th>الإرجاع</th></tr></thead>
              <tbody>
                <tr><td>العداد</td><td className="num">{num(pick.km)}</td><td className="num">{num(b.ret.km)}</td></tr>
                <tr><td>الوقود</td><td className="num">{pick.fuel}/8</td><td className="num">{b.ret.fuel}/8</td></tr>
                <tr><td>الوقت</td><td className="num">{fTime(b.end)}</td><td className="num">{fTime(b.ret.receivedAt)}</td></tr>
              </tbody>
            </table>
          </section>

          <section className="aj-card aj-sum">
            <h2 className="aj-h4">على العميل</h2>
            {rep.damages.filter((d) => d.decision.amount > 0).map((d) => <div key={d.id} className="aj-kv"><span>{d.type} — {d.part}</span><span>{num(d.decision.amount)}</span></div>)}
            {rep.fees.map((f) => <div key={f.id} className="aj-kv"><span>{f.label}</span><span>{num(f.amount)}</span></div>)}
            <div className="aj-kv total"><span>الإجمالي</span><span>{num(rep.total)} ريال</span></div>
            <p className="aj-muted aj-small">محسوب من شروط مكتبك: {rep.terms.insurance === 'comprehensive' ? `تأمين شامل، الحد الأقصى ${num(rep.terms.deductible)} ريال لكل ضرر` : 'ضد الغير، كامل التكلفة'}.</p>

            {editable ? (
              <>
                <Field label="حالة السيارة بعد الاعتماد">
                  <select className="aj-input" value={carStatus} onChange={(e) => setCarStatus(e.target.value)}>
                    <option value="available">متاحة للتأجير</option>
                    <option value="maintenance">صيانة</option>
                  </select>
                </Field>
                <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={!rep.ready} onClick={() => { approve(b.id, rep.total, carStatus); go('/office') }}>
                  اعتمد وأرسل للعميل
                </button>
                {!rep.ready && <p className="aj-muted aj-small aj-center">أكّد أو ارفض كل ملاحظة أول</p>}
              </>
            ) : rep.status === 'disputed' ? <p className="aj-small">اعتراض العميل: “{rep.reason}”</p> : null}
          </section>
        </aside>
      </div>
    </>
  )
}
