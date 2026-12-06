// Member 4 — booking summary and payment (test payment, no card data). Booking -> requested, waiting for the office.
import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { Icon, Progress } from '../../ui/index.js'
import { img } from '../../demo/data.js'
import { DEFAULT_FROM, DEFAULT_TO, toIso } from '../../demo/dates.js'
import { days as countDays, fLong, insuranceLine, num, officeOf } from '../../demo/logic.js'
import { useDemo } from '../../demo/store.jsx'
import '../pages.css'

const METHODS = [['mada', 'مدى'], ['apple', 'Apple Pay'], ['card', 'بطاقة ائتمانية']]

export default function Checkout() {
  const { carId } = useParams()
  const [p] = useSearchParams()
  const { cars, book, session, login } = useDemo()
  const [method, setMethod] = useState('mada')
  const [state, setState] = useState('idle') // idle | paying | done
  const [id, setId] = useState(null)
  const car = cars.find((c) => c.id === carId) ?? cars[0]
  const office = officeOf(car.office)
  const from = toIso(p.get('from') || DEFAULT_FROM())
  const to = toIso(p.get('to') || DEFAULT_TO())
  const n = countDays(from, to)
  const total = car.price * n

  const pay = () => {
    if (session?.role !== 'renter') login('renter')
    setState('paying')
    setTimeout(() => { setId(book(car.id, from, to)); setState('done') }, 1200)
  }

  if (state === 'done') {
    return (
      <div className="aj-wrap aj-section aj-narrow">
        <div className="aj-done">
          <span className="aj-done-i">{Icon.check}</span>
          <h1 className="aj-h2">تم الدفع</h1>
          <p className="aj-muted">طلبك عند {office.name}. يوصلك إشعار إذا قبله.</p>
        </div>
        <div className="aj-card">
          <Progress steps={['الدفع', 'موافقة المكتب', 'الاستلام']} at={1} />
        </div>
        <div className="aj-btns aj-center-row">
          <Link to="/my/bookings" className="aj-btn aj-btn-ink">حجوزاتي</Link>
          <Link to="/search" className="aj-btn aj-btn-ghost">رجوع للبحث</Link>
        </div>
        <p className="aj-muted aj-small aj-center">رقم الحجز {id}</p>
      </div>
    )
  }

  return (
    <div className="aj-wrap aj-section">
      <Link to={`/cars/${car.id}?from=${p.get('from') || ''}&to=${p.get('to') || ''}`} className="aj-back">{Icon.back} السيارة</Link>
      <h1 className="aj-h2">تأكيد الحجز</h1>
      <div className="aj-checkout">
        <section className="aj-card aj-pay">
          <h2 className="aj-h4">طريقة الدفع</h2>
          <div className="aj-methods" role="radiogroup" aria-label="طريقة الدفع">
            {METHODS.map(([v, l]) => (
              <button key={v} type="button" role="radio" aria-checked={method === v} className={method === v ? 'on' : ''} onClick={() => setMethod(v)}>
                <span className="aj-radio" />{l}
              </button>
            ))}
          </div>
          <p className="aj-test">{Icon.lock} دفع تجريبي: ما ينخصم أي مبلغ</p>
          <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={state === 'paying'} onClick={pay}>
            {state === 'paying' ? 'جاري الدفع…' : `ادفع ${num(total)} ريال`}
          </button>
          <p className="aj-muted aj-small">إذا رفض المكتب الطلب، يرجع لك المبلغ كامل.</p>
        </section>

        <aside className="aj-card aj-summary">
          <div className="aj-summary-car">
            <img src={img(car.photo, 400)} alt="" />
            <div>
              <p className="aj-h4">{car.name} {car.year}</p>
              <p className="aj-muted aj-small">{office.name} · {office.area}</p>
            </div>
          </div>
          <div className="aj-kv"><span>الاستلام</span><span>{fLong(from)}</span></div>
          <div className="aj-kv"><span>الإرجاع</span><span>{fLong(to)}</span></div>
          <div className="aj-kv"><span>التأمين</span><span>{insuranceLine(office.terms)}</span></div>
          <div className="aj-kv"><span>{num(car.price)} × {n}</span><span>{num(total)} ريال</span></div>
          <div className="aj-kv total"><span>الإجمالي</span><span>{num(total)} ريال</span></div>
        </aside>
      </div>
    </div>
  )
}
