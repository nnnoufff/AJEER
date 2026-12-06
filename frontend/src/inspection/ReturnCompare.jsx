// Member 1 — return: the same 8 guided photos -> odometer and fuel -> hand the key to the office.
// The office compares and reviews the damages in its dashboard (app/office/DamageReview.jsx).
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Empty, Field, FuelPicker, Icon } from '../ui/index.js'
import { officeOf } from '../demo/logic.js'
import { useDemo } from '../demo/store.jsx'
import CaptureFlow from './CaptureFlow.jsx'
import './inspection.css'

export default function ReturnCompare() {
  const { rentalId } = useParams()
  const { bookings, cars, submitReturn } = useDemo()
  const b = bookings.find((x) => x.id === rentalId)
  const [step, setStep] = useState(b?.returnSubmitted || b?.status === 'returned' ? 'done' : 'capture')
  const [km, setKm] = useState(String((b?.pickup?.km ?? 0) + 640))
  const [fuel, setFuel] = useState(6)
  if (!b) return <div className="aj-wrap aj-section"><Empty title="الحجز غير موجود" action={<Link to="/my/bookings" className="aj-btn aj-btn-ink">حجوزاتي</Link>} /></div>
  const car = cars.find((c) => c.id === b.car)
  const office = officeOf(car.office)

  return (
    <div className="aj-wrap aj-section aj-insp-page">
      <p className="aj-eyebrow">{car.name} {car.year} · {office.name}</p>
      <h1 className="aj-h2">الإرجاع</h1>

      {step === 'capture' && <CaptureFlow car={car} onFinish={() => setStep('readings')} />}

      {step === 'readings' && (
        <form className="aj-card aj-readings" onSubmit={(e) => { e.preventDefault(); submitReturn(b.id, Number(km), fuel); setStep('done') }}>
          <h2 className="aj-h4">العداد والوقود</h2>
          <Field label="قراءة العداد (كم)">
            <input className="aj-input" inputMode="numeric" value={km} onChange={(e) => setKm(e.target.value.replace(/\D/g, ''))} dir="ltr" />
          </Field>
          <div className="aj-field"><span className="aj-field-l">الوقود</span><FuelPicker value={fuel} onChange={setFuel} /></div>
          <p className="aj-muted aj-small">{Icon.camera} موظف المكتب يتأكد من القراءة عند الاستلام.</p>
          <button type="submit" className="aj-btn aj-btn-ink aj-btn-block" disabled={!km}>إنهاء الإرجاع</button>
        </form>
      )}

      {step === 'done' && (
        <div className="aj-done-box">
          <span className="aj-done-i">{Icon.key}</span>
          <h2 className="aj-h3">سلّم المفتاح لموظف المكتب</h2>
          <p className="aj-muted">يوصلك تقرير الإرجاع بعد ما يراجع المكتب السيارة.</p>
          <Link to="/my/bookings" className="aj-btn aj-btn-ink">حجوزاتي</Link>
        </div>
      )}
    </div>
  )
}
