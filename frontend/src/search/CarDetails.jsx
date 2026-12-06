// Member 3 — car details and booking box (Airbnb style: photo, facts, terms, sticky price box).
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Empty, Icon, Rating } from '../ui/index.js'
import { CATEGORIES, img } from '../demo/data.js'
import { DEFAULT_FROM, DEFAULT_TO, toIso } from '../demo/dates.js'
import { days as countDays, INSURANCE, isAvailable, num, officeOf } from '../demo/logic.js'
import { useDemo } from '../demo/store.jsx'
import './search.css'

export default function CarDetails() {
  const { carId } = useParams()
  const [p, setP] = useSearchParams()
  const go = useNavigate()
  const { cars, bookings } = useDemo()
  const car = cars.find((c) => c.id === carId)
  if (!car) return <div className="aj-wrap aj-section"><Empty title="السيارة غير موجودة" action={<Link className="aj-btn aj-btn-ink" to="/search">رجوع للبحث</Link>} /></div>

  const office = officeOf(car.office)
  const t = office.terms
  const from = p.get('from') || DEFAULT_FROM()
  const to = p.get('to') || DEFAULT_TO()
  const n = countDays(toIso(from), toIso(to))
  const free = car.status !== 'maintenance' && isAvailable(car.id, toIso(from), toIso(to), bookings)
  const set = (k, v) => { const x = new URLSearchParams(p); x.set(k, v); setP(x, { replace: true }) }

  const facts = [
    [Icon.seat, `${car.seats} مقاعد`],
    [Icon.car, CATEGORIES.find((c) => c.id === car.cat)?.label],
    [Icon.gauge, 'أوتوماتيك'],
    [Icon.shield, INSURANCE[t.insurance]],
  ]
  const terms = [
    ['التأمين', t.insurance === 'comprehensive' ? `شامل، والتحمّل ${num(t.deductible)} ريال` : 'ضد الغير: أي ضرر جديد عليك كامل'],
    ['التأخير', `${t.lateFeeHour} ريال لكل ساعة`],
    ['الوقود', `يُسلَّم ممتلئ · ${t.fuelFeeEighth} ريال لكل ثُمن ناقص`],
    ['الكيلومترات', `${t.kmPerDay} كم يومياً`],
    ['العمر', `${t.minAge} سنة وفوق`],
  ]

  return (
    <div className="aj-wrap aj-section">
      <Link to={`/search?from=${from}&to=${to}`} className="aj-back">{Icon.back} النتائج</Link>
      <div className="aj-detail">
        <div>
          <div className="aj-detail-photo"><img src={img(car.photo, 1400)} alt={`${car.name} ${car.year}`} /></div>
          <div className="aj-detail-head">
            <h1 className="aj-h2">{car.name} {car.year}</h1>
            <p className="aj-muted">{office.name} · {office.area}، {office.city} · <Rating value={office.rating} trips={office.trips} /></p>
          </div>
          <ul className="aj-facts">{facts.map(([i, l]) => <li key={l}>{i}{l}</li>)}</ul>

          <h2 className="aj-h4 aj-sub">شروط المكتب</h2>
          <div className="aj-terms">
            {terms.map(([k, v]) => <div key={k} className="aj-kv"><span>{k}</span><span>{v}</span></div>)}
          </div>
          <Link to={`/policy/${office.id}`} className="aj-link">الوثيقة كاملة {Icon.arrow}</Link>

          <h2 className="aj-h4 aj-sub">كيف يتم الاستلام</h2>
          <ol className="aj-how">
            <li><span>{Icon.camera}</span>تصوّر السيارة 8 صور من الجوال</li>
            <li><span>{Icon.shield}</span>النظام يسجّل الأضرار الموجودة</li>
            <li><span>{Icon.key}</span>تستلم المفتاح وتمشي</li>
          </ol>
        </div>

        <aside className="aj-book">
          <p className="aj-book-price"><b>{num(car.price)}</b> ريال/يوم</p>
          <div className="aj-book-dates">
            <label><span>الاستلام</span><input type="date" value={from} onChange={(e) => set('from', e.target.value)} /></label>
            <label><span>الإرجاع</span><input type="date" value={to} min={from} onChange={(e) => set('to', e.target.value)} /></label>
          </div>
          <div className="aj-kv"><span>{num(car.price)} × {n} {n === 1 ? 'يوم' : n === 2 ? 'يومين' : 'أيام'}</span><span>{num(car.price * n)} ريال</span></div>
          <div className="aj-kv total"><span>الإجمالي</span><span>{num(car.price * n)} ريال</span></div>
          {free ? (
            <button type="button" className="aj-btn aj-btn-ink aj-btn-block" onClick={() => go(`/checkout/${car.id}?from=${from}&to=${to}`)}>احجز</button>
          ) : (
            <p className="aj-alt-inline">{Icon.alert} محجوزة بهالتواريخ</p>
          )}
          <p className="aj-muted aj-small aj-center">ما ينخصم شي إذا رفض المكتب</p>
        </aside>
      </div>
    </div>
  )
}
