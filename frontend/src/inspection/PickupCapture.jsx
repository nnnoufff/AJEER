// Member 1 — pickup: 8 guided photos -> pickup report (damages already on the car) -> renter acknowledges.
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Empty, Icon, Pill } from '../ui/index.js'
import { DMG } from '../demo/data.js'
import { fLong, fTime, num, officeOf } from '../demo/logic.js'
import { useDemo } from '../demo/store.jsx'
import Blueprint from './Blueprint.jsx'
import CaptureFlow from './CaptureFlow.jsx'
import './inspection.css'

export default function PickupCapture() {
  const { rentalId } = useParams()
  const { bookings, cars, acknowledgePickup } = useDemo()
  const b = bookings.find((x) => x.id === rentalId)
  const [step, setStep] = useState(b?.status === 'active' ? 'done' : 'capture')
  const [agree, setAgree] = useState(false)
  if (!b) return <div className="aj-wrap aj-section"><Empty title="الحجز غير موجود" action={<Link to="/my/bookings" className="aj-btn aj-btn-ink">حجوزاتي</Link>} /></div>
  const car = cars.find((c) => c.id === b.car)
  const office = officeOf(car.office)
  const found = [{ ...DMG.oldScratch, state: 'pre_existing' }]

  return (
    <div className="aj-wrap aj-section aj-insp-page">
      <p className="aj-eyebrow">{car.name} {car.year} · {office.name}</p>
      <h1 className="aj-h2">الاستلام</h1>

      {step === 'capture' && <CaptureFlow car={car} onFinish={() => { setStep('scan'); setTimeout(() => setStep('report'), 1600) }} />}

      {step === 'scan' && (
        <div className="aj-scan" role="status"><span className="aj-spin" />نفحص الصور…</div>
      )}

      {step === 'report' && (
        <div className="aj-pick-report">
          <div className="aj-soft"><Blueprint damages={found} /></div>
          <div className="aj-card">
            <h2 className="aj-h4">تقرير الاستلام</h2>
            <p className="aj-muted aj-small">هذي الأضرار موجودة قبل استلامك، وما تنحسب عليك.</p>
            <ul className="aj-dl">
              {found.map((d) => (
                <li key={d.id}><Pill>سابق</Pill><span>{d.type} {d.severity} — {d.part}</span></li>
              ))}
            </ul>
            <div className="aj-kv"><span>العداد</span><span>{num(car.km)} كم</span></div>
            <div className="aj-kv"><span>الوقود</span><span>ممتلئ</span></div>
            <div className="aj-kv"><span>الصور</span><span>8 من 8 · مقفلة</span></div>
            <label className="aj-check">
              <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
              <span>أقر إن هذي حالة السيارة وقت الاستلام</span>
            </label>
            <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={!agree} onClick={() => { acknowledgePickup(b.id); setStep('done') }}>استلمت السيارة</button>
          </div>
        </div>
      )}

      {step === 'done' && (
        <div className="aj-done-box">
          <span className="aj-done-i">{Icon.key}</span>
          <h2 className="aj-h3">رحلة سعيدة</h2>
          <p className="aj-muted">الإرجاع {fLong(b.end)} الساعة {fTime(b.end)} في {office.name}</p>
          <Link to="/my/bookings" className="aj-btn aj-btn-ink">حجوزاتي</Link>
        </div>
      )}
    </div>
  )
}
